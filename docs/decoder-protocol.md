# H.264 decoder (same block 0x24070000): the stateful playback protocol

[Русская версия](decoder-protocol.ru.md)

Date of facts: 2026-12-04 (sub-investigation D1 on the SDK `m10v_ca7_rtos\...\fj\movie\h264\src\`
+ the EG C 2.60 decompilation; checks by disassembly during the consolidated verification).
The summary of the research series is listed under "Provenance".
The encoder side of the same block: [encoder-protocol.md](encoder-protocol.md).

Marks: [STATIC] — static analysis of our firmware; [SDK] — vendor sources (path:line);
[HYP] — hypothesis; [EST] — estimate.

## 1. The pipeline (per the SDK of a related board, same chip class)

1. **The CPU demuxes the container**: reads MP4/MOV (`media_meta\mp4\demux\src\demux.c`),
   replaces the 4-byte NAL lengths with `00 00 00 01` start codes — i.e. converts the stream
   to **AnnexB** (`demux.c:1797-1817`), adds AUD and feeds the codec **one frame at a time**
   with a timestamp (`H264_Decode_Video_Stream_Set`, `h264_decode.c:1741-1803`).
2. **Input buffer queue**: up to 32 "VCPB" banks (RB.h:365); the host sample table holds 500
   entries {serial, PTS, DTS, pic_size, pic_addr} (T_RB_INFOTABLE_VCPB, RB.h:1638-1644).
3. **The block does everything itself**: parses SPS/PPS/slices, keeps reference frames in its
   work areas (12 + 23 + 23 MB + a reference area of 20 YCC "VDPB" banks, RB.h:419-434; for
   4K ≈ 12.5 MB per bank) and puts the finished frame into one of the frame banks, then raises
   an interrupt. In V4L2 terms this is a **stateful decoder** — the simplest kind for us
   (the stateless Request API is not needed).
4. **Output is NV12M-equivalent**: YCbCr 4:2:0, 8-bit, two planes (Y and CbCr) with independent
   addresses; width aligned to **128**, lines to **32**, bank a multiple of **16 KB**; the
   C-plane offset within a bank is read from register **0x4D4**. Format proof: the display
   format `YCC420_RP_8BIT` during playback (`fj\disp\src\disp.c:1452-1456`).
5. **Display**: if the frame size equals the LCD size, the VDPB bank address goes straight to
   the display video layer (`BF_Disp_Set_Main_Addr`, disp.c:1408-1634, bank swap on VSYNC via
   LIBCTL) — **true zero-copy, the display scans the codec bank**. Otherwise the stock path
   downscales with the IIP resizer; our L-layer scaler (LRSZ) is enough for us.
6. The SC2000-family datasheet limit: **H.264 4Kp30 / HEVC 4Kp30** (AD04-00113-3E). For
   YouTube ≤1080p30 the headroom is huge (a 4K30 decoder ≈ 248 Mpixel/s).

PTS: the host sets it in the VCPB table; the block returns it in the VDPB table
(T_RB_INFOTABLE_VDPB, RB.h:1647-1653); the DISP task schedules display by PTS.

## 2. The codec receives NO firmware upload [STATIC]

The SDK of the related board downloads firmware (`RB_Cpu_Firm_Download(RB_CODEC_DEC)`,
h264_ribery.c:843-848), but the RB_* implementation is closed — **this does not apply to the Z50**:

- The base literal **0x24070000 occurs exactly once in the whole image** (in the read wrapper
  0x102BED0A; the write wrapper 0x102BF612 → 0x102BED04). Hence every access goes through
  these wrappers.
- **43 functions** use them (list: [`tools/xref_codec3.txt`](../tools/xref_codec3.txt)); the
  largest are the encoder parameter serializer 0x102AAC10 (1760 bytes) and the parameter
  loader 0x102BF7D0.
- 0x102BF7D0 was disassembled in full: it writes 34 **16-bit** halfwords into 0xA40-0xA7C (16),
  0xC40-0xC7C (16), 0xCE0, 0xDDC. These are parameters, not a program; no function contains a
  bulk-download loop with a computed offset.
- The EG boots the block with command **0xC00 = 0x800**. Where the block gets its program
  (chip ROM or an earlier boot stage) is not statically visible; for a driver it is enough to
  repeat what the firmware does. The strings RIBERY/RB_CODEC occur 0 times in the image.

## 3. Decoder registers (offsets from 0x24070000)

| Offset | Role | Notes |
|---|---|---|
| 0xC00 | commands | **0x800 boot**, 0x400 parameter-load mode, 0x1000 start, 0x2000/0x4000 reset/flush, **0x8000 stop** |
| 0xC28 / 0xC30 | status / ACK | ACK = write the read value back |
| 0xC24 | interrupt mask | the firmware writes 0x80 after the ACK |
| 0xC20 | readiness | bit 4 — busy (polled during 0x400; waits for it to **clear**) |
| 0x454 / **0x464** | encoder / **decoder** enable | bit 0x10 = "start" |
| 0x438 / 0x43C | indexed port map | write index → write value (`0x102AB2FA`); groups 0x40, sets 0x20 [HYP: semantics to be settled by the snapshot] |
| 0x440 | frame bank count | `count << 12`, then poll bit 0 (until it clears) |
| 0x490/0x494, 0x498/0x49C | the two input stream ring pairs | (`0x102AB374`); whether a pair is address+size or lo+hi — the snapshot will decide [HYP] |
| 0xA40-0xA7C, 0xC40-0xC7C, 0xCE0, 0xDDC | the 34 parameters | from the `*(0x119E1E20)` table in stock RAM |
| 0xBD0-0xBE0 | the 5 "FELST" words | meaning not decoded |
| **0xFC0** | FIFO pointer | bits [4:0] — the last decoded frame's bank number; bit 24 — "has data" during flush; bit 7 — busy during restart (polled until it clears) |
| **0xD08** | frame size in macroblocks | (byte0+1)×16 × (byte1+1)×16 |
| **0x4D4** | C-plane offset inside the bank | = the Y-part size |
| **0x4FC** | AXI error status | read on status bit 17, written back |
| 0x4B0/0x4C4, 0x4B4/0x4C8 | NAL rings (encoder logic, same block) | — |
| 0x404/0x408, 0x480, 0x4A4 | context config | shared with the encoder |

## 4. The interrupt: SPI 78 for the device tree [STATIC]

The IRQ name table of the workspace mirror (section eg1630_026000, see "Provenance") holds
**GIC SPI numbers** — they matched our device tree on SD 198, USB 204, UART2 158/159, Wi-Fi
SDIO 201. The firmware uses INTID = SPI + 32.

**Codec: the table gives `78:H264`; the firmware registers `0x6E` = 110 = 78 + 32.**
For the device tree: **`interrupts = <0 78 4>;`** (trigger 4 = level — like the neighbours [HYP],
to be confirmed in practice). Nearby: LCD 79, HDMI 100, AUDIO_IF_0/1 = 135/136, I2C 182-185.

The handler 0x102BED12 is shared with the encoder (see
[encoder-protocol.md](encoder-protocol.md) §3).

## 5. The decoder's status dispatch (0x104D5842, disassembled) [STATIC]

Bits of the 0xC28 word (numbered from 0):

| Bit | Event | What the handler does |
|---|---|---|
| **20** | **FRAME_DECODED** (`DECEVENT_FRAME_DECODED` = 2) | reads `0xFC0` → bank idx (5 bits), `0xD08` → size in MB, `0x4D4` → C offset; bank address = `client+0x14 + idx*4` (a table of up to 32 VDPB addresses in the client object); size = `(wMB*hMB*0x300)/2` = w*h*1.5 bytes; stores {size, y, c} and sends event 2 to the client |
| 16 / 21 | input buffer 1 free | `DECEVENT_H264BUFFER1_EMPTY` = 1 |
| 19 / 22 | input buffer 0 free | `DECEVENT_H264BUFFER0_EMPTY` = 0 |
| 17 | bus error | reads/writes back `0x4FC`, `DECEVENT_AXI_ERROR` = 5 |
| 18 | decode error | `DECEVENT_DEC_ERROR` = 3 |
| 24 | save/restore cycle | `DECEVENT_SAVED_OR_RESTORED` = 6, wakes the task |
| end | — | ACK again: 0xC30 = status |

The full event string table @0x1052CF88: 0 BUFFER0_EMPTY, 1 BUFFER1_EMPTY, 2 FRAME_DECODED,
3 DEC_ERROR, 4 VD_QUEUE_OVERFLOW, 5 AXI_ERROR, 6 SAVED_OR_RESTORED, 7 DECODE_END.

Flush/final frame 0x104D5AF8: 0xC00 = 0x80 → poll 0xFC0 (until the busy bit clears) →
read bank/sizes as above → notify the client → 0xC00 = 0x1000 → event 7 (DECODE_END).

The two input buffers (BUFFER0/BUFFER1) let the next chunk of stream be prepared while the
block processes the previous one — the same "two frame banks" scheme as in the WonderLantern
Wave5 models (EXPEED 7) and the SDK.

## 6. Clocks, power and strobes [HYP: the exact bit is unknown]

- SDK: codec clock `CLKSEL12.RIBCLK` (0x1D02102C, up to 466.67 MHz), strobe `CLKSTOP8.RIBCK`,
  reset `CRRRS.RIBSR`, power domain `PD_H264`. The Z50 windows are different.
- The EG enables a group of strobes by writing five words: `[0x04280078]=0x73FFFFFF, [+0x7C]=…,
  [+0x80]=0x01FFC1FF, [+0x84]=0x31FFFFFF, [+0x88]=0x4EE` (FUN_10053884; replayed by our SAPP
  loader, so under Linux the block is most likely already clocked). Which bit is the codec is
  not statically visible; **the candidate is bit 10 of the word 0x04280088** (the pgdump r89
  reads 0xEE where 0x4EE was written — exactly one bit differs) [HYP]. One CODECSNAP run settles it.
- No addressing limits were found: the firmware writes full 32-bit physical addresses [STATIC].

## 7. The Linux driver project (V4L2 stateful mem2mem, PLANNED)

- **Model**: a stateful decoder (Documentation/userspace-api/media/v4l/dev-decoder.html) —
  the block parses the stream and keeps reference frames; userspace feeds AnnexB
  (`V4L2_PIX_FMT_H264` → `V4L2_PIX_FMT_NV12M`).
- **Templates**: coda (the same "bitstream ring + frame banks + IRQ" school), rcar-vpu (the
  minimal stateful decoder without firmware, ~1300 lines), hantro (format/CTRL structure);
  VB2 + `vb2_dma_contig` (no IOMMU in our DTS).
- **DT node**: `h264@24070000 { compatible = "nikon,z50-h264"; reg = <0x24070000 0x1000>;
  interrupts = <0 78 4>; memory-region = <&codec_cma>; }` + a 96–128 MB reserved-memory.
- **Clocks/reset**: no clock driver exists — stubs: write the 5 strobes 0x04280078-88 (the
  FUN_10053884 values) + the PLL strobe 0x04287000 via a syscon node; the EG never touches the
  decoder reset — after the stock system the block is in a working state.
- **Start sequence**: strobes → 0xC00=0x800 → wait for the status IRQ (BOOT_END) → 0x4B8,
  0xC00=0x400 → wait for 0xC20.4 to clear → the 34 words (from the stock CODECSNAP) →
  0xC00=0x1000 → 0x440 (bank count) → port map 0x438/0x43C → input rings 0x490/0x494 ×2 →
  0x464 \| 0x10 → feed VCPBs.
- **Hardirq**: `status = readl(0x24070C28); writel(status, 0x24070C30);` + wake threaded;
  threaded: bit 20 → {idx = 0xFC0&0x1F; dims = 0xD08; c_off = 0x4D4; y = bank_table[idx];
  c = y + c_off} → vb2_buffer_done; bits 16/19/21/22 → an input buffer is free; errors →
  restart.
- **Effort estimate** [EST]: DT+platform+vb2+IRQ skeleton — 2-4 days; boot + the first frame
  (using CODECSNAP values) — 1-2 weeks; a full stateful driver (queues/flush/dynamic
  resolution + the NV12M API) — 3-6 weeks part-time; V4L2-compliance + GStreamer — another week.

## 8. What was not found (honest list)

- The closed RB_* library sources and the Ribery firmware binary in the SDK — absent (the rb
  directory contains only headers).
- The Z50 PMU register of the H264 domain — not found.
- The exact codec clock bit in the 0x04280078-88 window — not found (candidate: bit 10 of +0x88 [HYP]).
- The 34-word block values and the stock VCPB/VDPB addresses — runtime RAM, taken by a CODECSNAP.
- The semantics of the 0x490/0x494 pairs (lo/hi vs addr/size) — ambiguous; the snapshot decides.
- The exact 0xC28 bit map is partially reconstructed (bit 20 is solid; the rest follow the call
  order [HYP]).
- The meaning of "FELST" (0xBD0-0xBE0) — not decoded.
## Provenance

workspace: [`isledovania/2026-12-04-VIDEO-PLAYBACK-ITOGI-RU.md`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/isledovania/2026-12-04-VIDEO-PLAYBACK-ITOGI-RU.md) (the summary of the video-playback research series, Part I verbatim); [`mv10/evidence/irq-name-table-z50-z6-z30.txt`](https://github.com/n510z/z50-firmware-re/blob/main/mv10-workspace/evidence/irq-name-table-z50-z6-z30.txt) (the IRQ name table).
