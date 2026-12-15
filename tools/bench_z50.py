# -*- coding: utf-8 -*-
"""
Хост-стенд [UNI]: последовательность регистров драйвера Z50 (C 2.60) через
порт модели abaeyens qemu/expeed6_h264.c (коммит b0d6d4a).
Порт 1:1 по смещениям/битам/порядку; отличия порта перечислены в REPORT-RU.md.
Запуск: python -I -B bench_z50.py
"""
import sys, struct
sys.stdout.reconfigure(encoding='utf-8')

H264_STATUS, H264_ACK, H264_IRQ_EN, H264_ENABLE, H264_CMD = 0xc28, 0xc30, 0xc24, 0x454, 0xc00
H264_ST_SYNC = 0x80
RTOS_LO, RTOS_HI = 0xc1800000, 0xc6100000
RAM_SIZE = 512 * 1024 * 1024

# ---------------- модель (порт expeed6_h264.c) ----------------
class H264:
    def __init__(self):
        self.reg = {}                 # разреженный регфайл (0x1000/4)
        self.status = 0
        self.ending = False
        self.encode = True            # = env EXPEED_H264_ENCODE
        self.frames = 0
        self.bank_off = self.ring_off = 0
        self.bank_b = self.ring_b = 0
        self.in_addr = [0] * 64
        self.ram = bytearray(RAM_SIZE)
        self.expose_status = True     # правка для Z50 (оригинал: только при frame_ns)
        self.use_cfg_dims = False     # правка: W/H из 0xe00/e04 (оригинал: 1920x1080)
        self.guard_refusals = 0
        self.last_nal = []

    def put(self, addr, buf):
        if RTOS_LO <= addr < RTOS_HI:
            self.guard_refusals += 1
            return
        self.ram[addr:addr + len(buf)] = buf

    def read(self, off):
        if off == H264_STATUS and self.expose_status:
            return self.status
        return self.reg.get(off, 0)

    def write(self, off, val):
        self.reg[off] = val
        if off == 0x43c:
            self.in_addr[self.reg.get(0x438, 0) & 0x3f] = val
        if off == 0x4fc and (val & 0x1000):
            self.reg[0x4fc] = self.reg.get(0x4fc, 0) | 0x8000
        if off == H264_ACK:
            self.status &= ~val
        elif off == H264_IRQ_EN:
            pass
        elif off == H264_ENABLE and val == 1:
            pass  # оригинал: запуск периодического таймера
        elif off == H264_ENABLE and val == 2:
            pass  # оригинал: останов таймера
        elif off == 0x440 and (val & 1):
            self.frames = 0; self.bank_b = self.ring_b = 0
            self.bank_off = self.ring_off = 0
        elif off == H264_CMD and val == 0x2000:
            self.ending = True
            self.in_addr = [0] * 64

    def tick(self):
        self.status |= H264_ST_SYNC
        if self.ending:
            self.reg[0x4ac] = self.bank_off
            self.status |= 0x8000
            self.ending = False
        elif self.encode:
            self.encode_frame()

    # --- генератор битстрима: копия модели ---
    def encode_frame(self):
        bank = [self.reg.get(0x470) or self.reg.get(0x490) or 0, self.reg.get(0x474) or 0]
        bank_size = [self.reg.get(0x494, 0), self.reg.get(0x49c, 0)]
        ring = [self.reg.get(0x4b0, 0), self.reg.get(0x4b4, 0)]
        ring_size = [self.reg.get(0x4c4, 0), self.reg.get(0x4c8, 0)]
        gop = self.reg.get(0xe10, 0) & 0xfff
        if not bank[0] or not bank_size[0] or not ring[0] or not ring_size[0]:
            return
        if not bank_size[1]: bank[1] = 0
        if not ring_size[1]: ring[1] = 0
        if not bank[self.bank_b] or self.bank_off >= bank_size[self.bank_b]:
            self.bank_b = 0; self.bank_off = 0
        if not ring[self.ring_b]:
            self.ring_b = 0; self.ring_off = 0
        if not gop: gop = 30
        idr = (self.frames % gop) == 0
        k = self.frames % gop
        au = bytearray()
        nal = []
        au += bytes([0, 0, 0, 1, 0x09, 0xf0])
        nal.append((0, len(au), 9))
        y = c = None
        w_mb, h_mb = 120, 68
        if self.use_cfg_dims:
            W = self.reg.get(0xe00, 0) & 0x7fff
            H = self.reg.get(0xe04, 0) & 0x1fff
            if W and H:
                w_mb, h_mb = (W + 15) // 16, (H + 15) // 16
        if idr:
            rb = BitWriter(); h264_sps_rbsp(rb, w_mb, h_mb)
            at = len(au); h264_nal(au, 0x67, rb.bytes())
            nal.append((at, len(au) - at, 7))
            rb = BitWriter(); h264_pps_rbsp(rb)
            at = len(au); h264_nal(au, 0x68, rb.bytes())
            nal.append((at, len(au) - at, 8))
            idx = ((self.frames // 3) & 1) * 0x20 + 4 * (self.frames % 3)
            ya, ca = self.in_addr[idx & 0x3f], self.in_addr[(idx + 1) & 0x3f]
            W, H = w_mb * 16, h_mb * 16
            y = bytearray(W * H); c = bytearray(W * H // 2)
            if 0x80 not in (0,):
                for i in range(len(c)): c[i] = 0x80
            if ya and ca:
                y = self.ram[ya:ya + len(y)]
                c = self.ram[ca:ca + len(c)]
        rb = BitWriter()
        h264_slice_rbsp(rb, k, self.frames // gop, y, c, w_mb, h_mb)
        at = len(au); h264_nal(au, 0x65 if idr else 0x01, rb.bytes())
        nal.append((at, len(au) - at, 5 if idr else 1))
        a = bank[self.bank_b] + self.bank_off
        first = min(len(au), bank_size[self.bank_b] - self.bank_off)
        self.put(a, bytes(au[:first]))
        self.bank_off += first
        nxt = self.bank_b
        if self.bank_off == bank_size[self.bank_b]:
            nxt = self.bank_b ^ 1 if bank[self.bank_b ^ 1] else self.bank_b
            self.bank_off = 0
        self.bank_b = nxt
        if first < len(au):
            self.put(bank[nxt], bytes(au[first:]))
            self.bank_off = len(au) - first
        self.last_nal = []
        for off, ln, tp in nal:
            addr = a + off if off < first else bank[nxt] + off - first
            rec = struct.pack('<I', addr) + bytes([ln & 0xff, (ln >> 8) & 0xff,
                                                    (ln >> 16) & 0xff,
                                                    (tp << 3) | ((ln >> 24) & 7)])
            if self.ring_off + 8 > ring_size[self.ring_b]:
                self.ring_b = self.ring_b ^ 1 if ring[self.ring_b ^ 1] else self.ring_b
                self.ring_off = 0
            self.put(ring[self.ring_b] + self.ring_off, rec)
            self.ring_off += 8
            self.last_nal.append((addr, ln, tp, rec[7]))
        self.reg[0xea4] = len(nal)
        self.status |= 0x1000
        if self.frames % 3 == 2:
            self.status |= 0x20000 if ((self.frames // 3) & 1) else 0x10000
        self.frames += 1

class BitWriter:
    def __init__(self):
        self.b = bytearray(); self.acc = 0; self.n = 0
    def u(self, v, bits):
        for i in range(bits - 1, -1, -1):
            self.acc = (self.acc << 1) | ((v >> i) & 1)
            self.n += 1
            if self.n == 8:
                self.b.append(self.acc & 0xff); self.acc = 0; self.n = 0
    def ue(self, v):
        x = v + 1; ln = 0
        while (x >> ln) > 1: ln += 1
        self.u(0, ln); self.u(x, ln + 1)
    def se(self, v):
        self.ue(-2 * v if v <= 0 else 2 * v - 1)
    def align_zero(self):
        while self.n: self.u(0, 1)
    def trailing(self):
        self.u(1, 1); self.align_zero()
    def raw(self, data):
        assert self.n == 0
        self.b += data
    def bytes(self):
        return bytes(self.b)

def h264_sps_rbsp(w, w_mb=120, h_mb=68):
    w.u(100, 8); w.u(0, 8); w.u(40, 8)
    w.ue(0); w.ue(1); w.ue(0); w.ue(0)
    w.u(0, 1); w.u(0, 1)
    w.ue(0); w.ue(0); w.ue(4); w.ue(1); w.u(0, 1)
    w.ue(w_mb - 1); w.ue(h_mb - 1)
    w.u(1, 1); w.u(1, 1); w.u(1, 1)
    w.ue(0); w.ue(0); w.ue(0); w.ue(4)
    w.u(0, 1); w.trailing()

def h264_pps_rbsp(w):
    w.ue(0); w.ue(0)
    w.u(0, 1); w.u(0, 1)
    w.ue(0); w.ue(0); w.ue(0)
    w.u(0, 1); w.u(0, 2)
    w.se(0); w.se(0); w.se(0)
    w.u(1, 1); w.u(0, 1); w.u(0, 1)
    w.trailing()

def h264_slice_rbsp(w, k, idr_id, y, c, w_mb=120, h_mb=68):
    w.ue(0)
    w.ue(5 if k else 7)
    w.ue(0)
    w.u(1 if k else 0, 4)
    if not k:
        w.ue(idr_id & 0xffff)
    w.u((2 * k) & 0xff, 8)
    if k:
        w.u(0, 1); w.u(0, 1)
    else:
        w.u(0, 1); w.u(0, 1)
    w.se(0); w.ue(1)
    if k:
        w.ue(w_mb * h_mb)
        w.trailing()
        return
    W, H = w_mb * 16, h_mb * 16
    ys, cs = 1920 if W == 1920 else W, 1920 if W == 1920 else W
    for my in range(h_mb):
        for mx in range(w_mb):
            w.ue(25)          # I_PCM
            w.align_zero()
            mb = bytearray(384)
            for r in range(16):
                yy = min(my * 16 + r, H - 1)
                if y is not None:
                    mb[r * 16:(r + 1) * 16] = y[yy * ys + mx * 16: yy * ys + mx * 16 + 16]
            for r in range(8):
                cy = min(my * 8 + r, H // 2 - 1)
                for i in range(8):
                    if c is not None:
                        mb[256 + r * 8 + i] = c[cy * cs + (mx * 8 + i) * 2]
                        mb[320 + r * 8 + i] = c[cy * cs + (mx * 8 + i) * 2 + 1]
            w.raw(bytes(mb))
    w.trailing()

def h264_nal(au, header, rbsp):
    au += bytes([0, 0, 0, 1, header])
    zeros = 0
    for c in rbsp:
        if zeros >= 2 and c <= 3:
            au.append(3); zeros = 0
        au.append(c)
        zeros = 0 if c else zeros + 1

# ---------------- водитель: последовательность драйвера Z50 ----------------
class Bench:
    def __init__(self, W, H, mb, gop=30, cfg_dims=False, expose=True):
        self.s = H264()
        self.s.use_cfg_dims = cfg_dims
        self.s.expose_status = expose
        self.W, self.H, self.mb, self.gop = W, H, mb, gop
        self.hangs = 0
        self.bank0 = (0x08000000, 0x00800000)
        self.bank1 = (0x04000000, 0x00400000)
        self.ring0 = 0x10000000; self.ring1 = 0x10004000; self.ring_sz = 0x4000
        self.Y = 0x1e000000; self.UV = self.Y + 3984 * 2178
        self.roff = 0

    def rd(self, off): return self.s.read(off)
    def wr(self, off, val): self.s.write(off, val)

    def poll(self, off, mask, where):
        for _ in range(4):
            if self.rd(off) & mask:
                return
        self.hangs += 1
        print(f"  [РАСХОЖДЕНИЕ] опрос 0x{off:x} бит 0x{mask:x} ({where}): модель держит 0 "
              f"-> на камере вечный цикл")

    def drv_init(self):  # 104d5cea
        print("== drv_init (104d5cea) ==")
        self.rd(0x4f0)
        self.wr(0xc00, 0x800)
        for clear in (0x7, 0xd, 0xe, 0xb):   # 102bf410/43a/464/48e(1)
            v = self.rd(0x4f0); self.wr(0x4f0, v & clear)
        print(f"  0x4f0 после очистки = 0x{self.rd(0x4f0):x}")

    def record_start(self):  # 104d5f92
        print(f"== drv_record_start: {self.W}x{self.H}, MB={self.mb}, GOP={self.gop} ==")
        # 102bf7d0
        self.wr(0x4b8, 0x12345678)
        self.wr(0xc00, 0x400)
        self.poll(0xc20, 0x10, "102bf7d0 после команды 0xc00=0x400")
        for i in range(16):
            self.wr(0xa40 + 4 * i, 0x11111111)
            self.wr(0xc40 + 4 * i, 0x22222222)
        self.wr(0xce0, 0x33333333); self.wr(0xddc, 0x44444444)
        self.wr(0xc00, 0x1000)
        self.wr(0x464, 0x10)
        # 102aac10 (сокращённо, значимые для модели)
        self.wr(0xe00, 0x8000 | self.W)
        self.wr(0xe04, self.H)
        self.wr(0xe0c, 29)
        self.wr(0xe10, self.gop & 0xfff)
        self.wr(0xe30, 0x42); self.wr(0xe34, 51)
        self.wr(0xc80, self.mb); self.wr(0xc84, self.mb & 0xffff)
        self.wr(0xc88, (self.mb & 0x3fffff) >> 16)
        # 102ab4c0 -> 102ab3d6(порт 0, флаг 0)
        self.wr(0x404, self.Y); self.wr(0x408, self.UV)
        self.wr(0x480, 3984 | 0x40000000 | (0xF90 << 14))
        self.bank_upload(0, 0, *self.bank0)
        self.bank_upload(0, 1, *self.bank1)
        self.wr(0x4a4, 0)
        self.wr(0x4b0, self.ring0); self.wr(0x4c4, self.ring_sz)
        self.wr(0x4b4, self.ring1); self.wr(0x4c8, self.ring_sz)
        for j in range(3):   # 102ab2fa: полосы 0 и 0x20
            base = self.Y + j * (3984 * 2178 * 3 // 2)
            uvb = self.UV + j * (3984 * 2178 * 3 // 2)
            for band in (0x40, 0x40 | 0x20):
                self.wr(0x438, band | 4 * j); self.wr(0x43c, base)
                self.wr(0x438, band | 4 * j + 1); self.wr(0x43c, uvb)
        self.wr(0x440, 1 << 12)   # 102ab4c0: число буферов << 12
        v = self.rd(0x440)
        print(f"  0x440 = 0x{v:x} (бит0={v & 1}) - оригинальная модель стартует только при бите0")
        for off, ch in ((0xbd0, 0x46), (0xbd4, 0x45), (0xbd8, 0x4c), (0xbdc, 0x53), (0xbe0, 0x54)):
            self.wr(off, ch)   # 102bf91c
        self.wr(0x454, 2)      # 102bf4c4

    def bank_upload(self, flag, bankno, addr, size):  # 102ab374 (порт 0)
        ra = {0: {0: 0x490, 1: 0x498}, 1: {0: 0x470, 1: 0x474}}[flag][bankno]
        sa = 0x494 if bankno == 0 else 0x49c
        self.wr(ra, addr)
        # 102ab374: do{} while ((val & 1) != 0) - ждут СБРОСА бита 0
        v = self.rd(ra)
        if v & 1:
            self.hangs += 1
            print(f"  [РАСХОЖДЕНИЕ] банк 0x{ra:x}: бит0 не сбросился")
        self.wr(sa, size)

    def next_frame(self):  # 104d6062
        self.wr(0xc00, 0x1000)
        self.wr(0x464, 0x10)
        self.wr(0xc00, 0x8000)
        self.wr(0x454, 1)      # 102bf50e: 0x454=1 + ожидание события

    def stop(self):  # 104d60ba
        self.wr(0xc00, 0x2000)
        self.wr(0x464, 0x10)

    def irq_and_task(self):  # 102bed12 + 104d5356
        st = self.rd(0xc28)
        if not st:
            return
        self.wr(0xc30, st)
        if st & 0x1000:
            nnal = self.rd(0xea4)
            print(f"  IRQ: статус 0x{st:x}, NAL={nnal}")
            for i in range(nnal):
                rec = self.s.ram[self.ring0 + self.roff: self.ring0 + self.roff + 8]
                self.roff = (self.roff + 8) % self.ring_sz
                addr, = struct.unpack('<I', rec[:4])
                ln = rec[4] | (rec[5] << 8) | (rec[6] << 16) | ((rec[7] & 7) << 24)
                tp = rec[7] >> 3
                tn = {1: 'P', 5: 'IDR', 7: 'SPS', 8: 'PPS', 9: 'AUD'}.get(tp, '?')
                ok = self.s.ram[addr:addr + 4] == b'\x00\x00\x00\x01'
                sc = '' if ok else '  [РАСХОЖДЕНИЕ] нет стартового кода!'
                print(f"    NAL тип {tp:2d} ({tn:3s}) адрес 0x{addr:08x} длина {ln:7d} "
                      f"(byte7=0x{rec[7]:02x}){sc}")
        if st & 0x8000:
            print(f"  IRQ: завершение (бит 15): 0x4ac={self.rd(0x4ac)} байт, "
                  f"0x4a4=0x{self.rd(0x4a4):x}")

def run(name, **kw):
    print(f"\n--- {name} ---")
    b = Bench(**kw)
    b.drv_init()
    b.record_start()
    for _ in range(3):
        b.next_frame()
        b.s.tick()      # период EXPEED_H264=fe (~33 мс)
        b.irq_and_task()
    b.stop()
    b.s.tick()
    b.irq_and_task()
    return b

b1 = run("прогон 1: оригинальная модель (1080p захардкожена), GOP 30",
         W=1920, H=1080, mb=8160)
b2 = run("прогон 2: правки (статус всегда + размеры из 0xe00/e04), 4K",
         W=3840, H=2160, mb=32400, cfg_dims=True)

print("\n--- прогон 3: зависания ---")
b3 = Bench(3840, 2160, 32400)
b3.s.expose_status = False   # как в оригинале без env EXPEED_H264
print(f"  чтение 0xc20 (ждут бит 4): 0x{b3.rd(0xc20):x}")
print(f"  чтение 0xfc0 (ждут бит 24): 0x{b3.rd(0xfc0):x}")
print(f"  чтение 0xc28 без env: 0x{b3.rd(0xc28):x} -> IRQ 110 не приходит, задача ждёт вечно")

print("\n--- прогон 4: путь 0x440|1 (102aa77a, перезапуск сессии) ---")
b4 = Bench(1920, 1080, 8160)
b4.drv_init(); b4.record_start()
for _ in range(3):
    b4.next_frame(); b4.s.tick(); b4.irq_and_task()
print(f"  frames={b4.s.frames}; драйвер пишет 0x440 = 0x10244001 (бит0=1)")
b4.wr(0x440, (0x02 << 24) | (0x02 << 16) | (1 << 12) | 1)
print(f"  после: frames={b4.s.frames} bank_off=0x{b4.s.bank_off:x} ring_off=0x{b4.s.ring_off:x} "
      f"-> счётчик GOP сброшен (каждый кадр станет IDR до конца записи)")

print(f"\nИТОГО зависаний на опросах: {b1.hangs + b2.hangs + b4.hangs}")
print("статус после стопа (прогон 1):", f"0x{b1.s.status:x}")
