/*
 * Порт qemu\expeed6_h264.c (abaeyens_qemu-expeed, коммит b0d6d4a) на хостовой C
 * без зависимостей QEMU. Логика обработчика регистров и генератора битстрима
 * перенесена 1:1 (те же смещения, биты, порядок), кроме:
 *  - таймер QEMU заменён явным вызовом h264_tick();
 *  - address_space_write/read -> memcpy в плоскую память гостя;
 *  - условие "if (s->frame_ns && off == H264_STATUS)" в read убрано
 *    (в оригинале статус 0xc28 отдаётся только при заданном EXPEED_H264);
 *  - expeed6_dma_guard_ok -> проверка диапазона RTOS 0xc1800000-0xc6100000.
 * Всё остальное - копия оригинала (константы, биты, порядок записей).
 */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <stdio.h>

#define H264_SIZE    0x1000
#define H264_GIC_IRQ 110
#define H264_STATUS  0xc28
#define H264_ACK     0xc30
#define H264_IRQ_EN  0xc24
#define H264_ENABLE  0x454
#define H264_CMD     0xc00
#define H264_ST_SYNC 0x80

typedef struct {
    uint32_t reg[H264_SIZE / 4];
    uint32_t status;
    int ending;
    int encode;
    uint32_t frames;
    uint32_t bank_off, ring_off;
    uint32_t bank_b, ring_b;
    uint32_t in_addr[64];
    uint8_t *ram;
    uint64_t ram_size;
    /* журнал для стенда */
    int last_nal_count;
    int guard_refusals;
} H264;

/* guard из expeed6.c: RTOS_MEM_LO 0xc1800000, RTOS_MEM_HI 0xc6100000 */
static int put(H264 *s, uint32_t addr, const void *buf, uint32_t len)
{
    if (addr >= 0xc1800000u && /* частичное пересечение */
        addr < 0xc6100000u && (addr + len > 0xc1800000u)) {
        s->guard_refusals++;
        return 0;
    }
    if ((uint64_t)addr + len > s->ram_size) {
        return 0;
    }
    memcpy(s->ram + addr, buf, len);
    return 1;
}

/* --- битрайтер: копия h264_u/ue/se/align/trailing --- */
typedef struct {
    uint8_t *b;
    uint32_t cap, len;
    uint32_t acc;
    int n;
} H264Bits;

static void bput(H264Bits *w, uint8_t c)
{
    if (w->len < w->cap) {
        w->b[w->len++] = c;
    }
}

static void h264_u(H264Bits *w, uint32_t v, int bits)
{
    for (int i = bits - 1; i >= 0; i--) {
        w->acc = w->acc << 1 | ((v >> i) & 1);
        if (++w->n == 8) {
            bput(w, (uint8_t)w->acc);
            w->acc = 0;
            w->n = 0;
        }
    }
}

static void h264_ue(H264Bits *w, uint32_t v)
{
    uint64_t x = (uint64_t)v + 1;
    int len = 0;
    while ((x >> len) > 1) {
        len++;
    }
    h264_u(w, 0, len);
    h264_u(w, (uint32_t)x, len + 1);
}

static void h264_se(H264Bits *w, int32_t v)
{
    h264_ue(w, v <= 0 ? (uint32_t)(-2 * v) : (uint32_t)(2 * v - 1));
}

static void h264_align_zero(H264Bits *w)
{
    while (w->n) {
        h264_u(w, 0, 1);
    }
}

static void h264_trailing(H264Bits *w)
{
    h264_u(w, 1, 1);
    h264_align_zero(w);
}

static void h264_nal(uint8_t *out, uint32_t *outlen, uint8_t header, const uint8_t *rbsp, uint32_t rbsplen)
{
    static const uint8_t sc[4] = { 0, 0, 0, 1 };
    uint32_t o = *outlen;
    memcpy(out + o, sc, 4); o += 4;
    out[o++] = header;
    int zeros = 0;
    for (uint32_t i = 0; i < rbsplen; i++) {
        uint8_t c = rbsp[i];
        if (zeros >= 2 && c <= 3) {
            out[o++] = 3;
            zeros = 0;
        }
        out[o++] = c;
        zeros = c ? 0 : zeros + 1;
    }
    *outlen = o;
}

/* --- SPS/PPS/slice: копия, но W/H берутся из регистров 0xe00/0xe04
 *     (в оригинале захардкожено 120x68 MB = 1920x1080; здесь
 *     h264_use_cfg_dims=1 включает вариант "как должно быть для Z50") --- */
int h264_use_cfg_dims = 0;

#define H264_W_MB 120
#define H264_H_MB 68

static void h264_sps_rbsp(H264Bits *w, int w_mb, int h_mb)
{
    h264_u(w, 100, 8);
    h264_u(w, 0, 8);
    h264_u(w, 40, 8);
    h264_ue(w, 0);
    h264_ue(w, 1);
    h264_ue(w, 0);
    h264_ue(w, 0);
    h264_u(w, 0, 1);
    h264_u(w, 0, 1);
    h264_ue(w, 0);
    h264_ue(w, 0);
    h264_ue(w, 4);
    h264_ue(w, 1);
    h264_u(w, 0, 1);
    h264_ue(w, w_mb - 1);
    h264_ue(w, h_mb - 1);
    h264_u(w, 1, 1);
    h264_u(w, 1, 1);
    h264_u(w, 1, 1);
    h264_ue(w, 0);
    h264_ue(w, 0);
    h264_ue(w, 0);
    h264_ue(w, 4);
    h264_u(w, 0, 1);
    h264_trailing(w);
}

static void h264_pps_rbsp(H264Bits *w)
{
    h264_ue(w, 0);
    h264_ue(w, 0);
    h264_u(w, 0, 1);
    h264_u(w, 0, 1);
    h264_ue(w, 0);
    h264_ue(w, 0);
    h264_ue(w, 0);
    h264_u(w, 0, 1);
    h264_u(w, 0, 2);
    h264_se(w, 0);
    h264_se(w, 0);
    h264_se(w, 0);
    h264_u(w, 1, 1);
    h264_u(w, 0, 1);
    h264_u(w, 0, 1);
    h264_trailing(w);
}

static void h264_slice_rbsp(H264Bits *w, uint32_t k, uint32_t idr_id,
                            const uint8_t *y, const uint8_t *c, int w_mb, int h_mb)
{
    h264_ue(w, 0);
    h264_ue(w, k ? 5 : 7);
    h264_ue(w, 0);
    h264_u(w, k ? 1 : 0, 4);
    if (!k) {
        h264_ue(w, idr_id & 0xffff);
    }
    h264_u(w, (2 * k) & 0xff, 8);
    if (k) {
        h264_u(w, 0, 1);
        h264_u(w, 0, 1);
    } else {
        h264_u(w, 0, 1);
        h264_u(w, 0, 1);
    }
    h264_se(w, 0);
    h264_ue(w, 1);
    if (k) {
        h264_ue(w, (uint32_t)(w_mb * h_mb));
        h264_trailing(w);
        return;
    }
    int W = w_mb * 16, H = h_mb * 16;
    uint32_t ystride = 1920, cstride = 1920;
    for (int my = 0; my < h_mb; my++) {
        for (int mx = 0; mx < w_mb; mx++) {
            h264_ue(w, 25);
            h264_align_zero(w);
            uint8_t mb[384];
            for (int r = 0; r < 16; r++) {
                int yy = my * 16 + r < H ? my * 16 + r : H - 1;
                memcpy(mb + r * 16, y + yy * ystride + mx * 16, 16);
            }
            for (int r = 0; r < 8; r++) {
                int cy = my * 8 + r < H / 2 ? my * 8 + r : H / 2 - 1;
                for (int i = 0; i < 8; i++) {
                    mb[256 + r * 8 + i] = c[cy * cstride + (mx * 8 + i) * 2];
                    mb[320 + r * 8 + i] = c[cy * cstride + (mx * 8 + i) * 2 + 1];
                }
            }
            for (int i = 0; i < 384; i++) {
                bput(w, mb[i]);
            }
        }
    }
    h264_trailing(w);
}

/* --- gen frame: копия expeed6_h264_encode_frame --- */
static void expeed6_h264_encode_frame(H264 *s)
{
    uint32_t bank[2] = { s->reg[0x470 / 4] ? s->reg[0x470 / 4] : s->reg[0x490 / 4], s->reg[0x474 / 4] };
    uint32_t bank_size[2] = { s->reg[0x494 / 4], s->reg[0x49c / 4] };
    uint32_t ring[2] = { s->reg[0x4b0 / 4], s->reg[0x4b4 / 4] },
             ring_size[2] = { s->reg[0x4c4 / 4], s->reg[0x4c8 / 4] };
    uint32_t gop = s->reg[0xe10 / 4] & 0xfff;
    if (!bank[0] || !bank_size[0] || !ring[0] || !ring_size[0]) {
        return;
    }
    if (!bank_size[1]) {
        bank[1] = 0;
    }
    if (!ring_size[1]) {
        ring[1] = 0;
    }
    if (!bank[s->bank_b] || s->bank_off >= bank_size[s->bank_b]) {
        s->bank_b = 0;
        s->bank_off = 0;
    }
    if (!ring[s->ring_b]) {
        s->ring_b = 0;
        s->ring_off = 0;
    }
    if (!gop) {
        gop = 30;
    }
    int idr = ((s->frames % gop) == 0);
    uint32_t k = s->frames % gop;
    static uint8_t au[8u * 1024u * 1024u];
    uint32_t aulen = 0;
    struct { uint32_t off, len; uint8_t type; } nal[4];
    unsigned n = 0;
    static const uint8_t h264_aud[] = { 0, 0, 0, 1, 0x09, 0xf0 };
    memcpy(au + aulen, h264_aud, sizeof(h264_aud));
    nal[n].off = 0; nal[n].len = sizeof(h264_aud); nal[n].type = 9; n++;
    static uint8_t y[1920 * 1080], c[1920 * 540];
    const uint8_t *yp = NULL, *cp = NULL;
    int w_mb = H264_W_MB, h_mb = H264_H_MB;
    if (h264_use_cfg_dims) {
        uint32_t W = s->reg[0xe00 / 4] & 0x7fff;
        uint32_t H = s->reg[0xe04 / 4] & 0x1fff;
        if (W && H) {
            w_mb = (W + 15) / 16;
            h_mb = (H + 15) / 16;
        }
    }
    static uint8_t slicebuf[8u * 1024u * 1024u];
    if (idr) {
        for (int t = 0; t < 2; t++) {
            uint8_t rb[64];
            uint32_t rbl = 0;
            H264Bits w = { rb, sizeof(rb), 0, 0, 0 };
            uint32_t at = aulen;
            if (t == 0) {
                h264_sps_rbsp(&w, w_mb, h_mb);
                h264_nal(au, &aulen, 0x67, rb, rbl ? rbl : w.len);
            } else {
                h264_pps_rbsp(&w);
                h264_nal(au, &aulen, 0x68, rb, w.len);
            }
            nal[n].off = at; nal[n].len = aulen - at; nal[n].type = t ? 8 : 7; n++;
        }
        unsigned idx = ((s->frames / 3) & 1) * 0x20 + 4 * (s->frames % 3);
        uint32_t ya = s->in_addr[idx & 0x3f], ca = s->in_addr[(idx + 1) & 0x3f];
        yp = y; cp = c;
        memset(y, 0, sizeof(y));
        memset(c, 0x80, sizeof(c));
        if (ya && ca && ya + sizeof(y) <= s->ram_size && ca + sizeof(c) <= s->ram_size) {
            memcpy(y, s->ram + ya, sizeof(y));
            memcpy(c, s->ram + ca, sizeof(c));
        }
    }
    {
        H264Bits w = { slicebuf, sizeof(slicebuf), 0, 0, 0 };
        uint32_t at = aulen;
        h264_slice_rbsp(&w, k, s->frames / gop, yp, cp, w_mb, h_mb);
        h264_nal(au, &aulen, idr ? 0x65 : 0x01, slicebuf, w.len);
        nal[n].off = at; nal[n].len = aulen - at; nal[n].type = idr ? 5 : 1; n++;
    }
    uint32_t a = bank[s->bank_b] + s->bank_off, first = aulen < bank_size[s->bank_b] - s->bank_off ? aulen : bank_size[s->bank_b] - s->bank_off;
    put(s, a, au, first);
    s->bank_off += first;
    unsigned next = s->bank_b;
    if (s->bank_off == bank_size[s->bank_b]) {
        next = bank[s->bank_b ^ 1] ? s->bank_b ^ 1 : s->bank_b;
        s->bank_off = 0;
    }
    s->bank_b = next;
    if (first < aulen) {
        put(s, bank[next], au + first, aulen - first);
        s->bank_off = aulen - first;
    }
    for (unsigned i = 0; i < n; i++) {
        uint8_t rec[8];
        rec[0] = (uint8_t)(nal[i].off < first ? (a + nal[i].off) : (bank[next] + nal[i].off - first));
        rec[1] = (uint8_t)((nal[i].off < first ? (a + nal[i].off) : (bank[next] + nal[i].off - first)) >> 8);
        rec[2] = (uint8_t)((nal[i].off < first ? (a + nal[i].off) : (bank[next] + nal[i].off - first)) >> 16);
        rec[3] = (uint8_t)((nal[i].off < first ? (a + nal[i].off) : (bank[next] + nal[i].off - first)) >> 24);
        rec[4] = nal[i].len & 0xff;
        rec[5] = (nal[i].len >> 8) & 0xff;
        rec[6] = (nal[i].len >> 16) & 0xff;
        rec[7] = (uint8_t)(nal[i].type << 3 | ((nal[i].len >> 24) & 7));
        if (s->ring_off + 8 > ring_size[s->ring_b]) {
            s->ring_b = ring[s->ring_b ^ 1] ? s->ring_b ^ 1 : s->ring_b;
            s->ring_off = 0;
        }
        put(s, ring[s->ring_b] + s->ring_off, rec, sizeof(rec));
        s->ring_off += 8;
    }
    s->reg[0xea4 / 4] = n;
    s->last_nal_count = n;
    s->status |= 0x1000;
    if (s->frames % 3 == 2) {
        s->status |= ((s->frames / 3) & 1) ? 0x20000 : 0x10000;
    }
    s->frames++;
}

/* --- sync-tick: копия expeed6_h264_sync --- */
void h264_tick(H264 *s)
{
    s->status |= H264_ST_SYNC;
    if (s->ending) {
        s->reg[0x4ac / 4] = s->bank_off;
        s->status |= 0x8000;
        s->ending = 0;
    } else if (s->encode) {
        expeed6_h264_encode_frame(s);
    }
}

/* 1 = правка для Z50: статус на 0xc28 отдаётся всегда.
 * 0 = поведение оригинала: только когда frame_ns != 0 (env EXPEED_H264*). */
int h264_expose_status = 1;

uint32_t h264_read(H264 *s, uint32_t off)
{
    if (off == H264_STATUS && h264_expose_status) {
        return s->status;
    }
    return (off / 4 < H264_SIZE / 4) ? s->reg[off / 4] : 0;
}

void h264_write(H264 *s, uint32_t off, uint32_t val)
{
    if (off / 4 < H264_SIZE / 4) {
        s->reg[off / 4] = val;
    }
    if (off == 0x43c) {
        s->in_addr[s->reg[0x438 / 4] & 0x3f] = val;
    }
    if (off == 0x4fc && (val & 0x1000)) {
        s->reg[0x4fc / 4] |= 0x8000;
    }
    if (off == H264_ACK) {
        s->status &= ~val;
    } else if (off == H264_IRQ_EN) {
        /* уровень прерывания пересчитывается */
    } else if (off == H264_ENABLE && val == 1) {
        /* оригинал: запуск периодического таймера кадров */
    } else if (off == H264_ENABLE && val == 2) {
        /* останов таймера */
    } else if (off == 0x440 && (val & 1)) {
        s->ending = 0;
        s->frames = 0;
        s->bank_b = s->ring_b = 0;
        s->bank_off = s->ring_off = 0;
    } else if (off == H264_CMD && val == 0x2000) {
        s->ending = 1;
        memset(s->in_addr, 0, sizeof(s->in_addr));
    }
}
