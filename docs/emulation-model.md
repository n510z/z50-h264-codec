# Codec emulation: the abaeyens model, 3 mandatory fixes, qemu-bench

[Русская версия](emulation-model.ru.md)

Date of facts: 2026-12-04 (sub-investigation E2a + a consolidated check; the summary of the
research series is listed under "Provenance"). Marks: [CODE] — read in a file of an external
repository (file:lines); [UNI] — executed on a host stand; [V] — re-verified during the
consolidated check; [HYP] — hypothesis; [EST] — estimate.

## 1. The public model that matches the Z50 driver

[`model/expeed6_h264.c`](../model/expeed6_h264.c) — 519 lines, **GPL-2.0-or-later**, © 2026 Arne
Baeyens, from the `abaeyens/qemu-expeed` repository (**Z6II — the same EXPEED 6**; QEMU 9.1;
copied with the header untouched). The model implements the register protocol of our chip
generation's encoder: the 0x24070000 window, IRQ **110**, status 0xC28 / ACK 0xC30 / mask 0xC24,
bitstream banks 0x470/0x474 (with a 0x490 fallback) and sizes 0x494/0x49C, the NAL rings
0x4B0/0x4B4 with sizes 0x4C4/0x4C8, the plane windows 0x438/0x43C, GOP 0xE10, the NAL counter
0xEA4 and the 8-byte NAL record `{addr32, len24, byte7 = type<<3 | len>>24}`. All of these match
the Z50 C 2.60 driver ([encoder-protocol.md](encoder-protocol.md)); the cross-check is §5 of the
E2a report, and the key C-file lines were re-verified during the consolidated check [V].

What the model does **not** have: real encoding. The IDR is a byte-for-byte I_PCM copy of the
frame (3.1 MB for 1080p, 18.7 MB for 4K), P-frames are empty (skip). The file is formally valid
H.264, but the picture is static and the frames are 6–40× larger than real ones (the camera
writes ~0.5 MB/frame at ~120 Mbit/s).

## 2. The three mandatory port fixes (the final list after the consolidated check)

1. **The model is always active.** In the original, status 0xC28 is only readable when an env
   variable is set (`EXPEED_H264=fe`/a number), and the frame timer and interrupt do not work
   without env — the firmware task sleeps in `nk_evf_wait_or` forever. Required: the status is
   always visible; the timer and IRQ run without env variables.
2. **Frame dimensions from 0xE00/0xE04** (W = val&0x7FFF, H = val&0x1FFF) instead of the
   hardcoded 1920×1080 (120×68 MB); also reflect the size in macroblocks in **0xD08** — the
   firmware computes the frame size from it during restart (`(byte0+1)×(byte1+1)×384`), while
   the model answers 0.
3. **The second bank base from 0x498** when 0x474 is empty. Without it, on a 4K stand run the
   tail of the frame overwrites the bank start (visible in
   [bench_run.txt](../evidence/bench_run.txt), run 2: "no start code").

Separately: the **interrupt number**. The firmware registers 110, abaeyens uses 110, but our
hook in `nikon-z50-display.c:395` raises 106. That code is dead today (`raise_irq` is always
false); when embedding the model, change it to 110. Our QEMU
(`nikon-z50-v6-models.h:1371-1410`) keeps the encoder as readback-only and deliberately never
claims to encode — after a fabricated-completion incident this is a conscious decision (the model
is maintained in the [z50-qemu-emulator](https://github.com/n510z/z50-qemu-emulator/blob/main/README.md) repository).

Do not change the byte7 bit packing or the ring structure — they already match.

## 3. The host stand [UNI] — the protocol, executed (not only disassembled)

[`tools/bench_z50.py`](../tools/bench_z50.py) — a 1:1 Python port of the model (registers, bits,
the bit writer, SPS/PPS/slice, NAL writing) plus the Z50 driver sequence transcribed from the
decompilation (init 0x104D5CEA → start 0x104D5F92 → frames 0x104D6062 + tick + IRQ/task →
stop 0x104D60BA). A C port of the same model — [`tools/h264_port.c`](../tools/h264_port.c)
(not compiled; kept for future integration). The run log —
[`evidence/bench_run.txt`](../evidence/bench_run.txt); the run was rerun during the consolidated
check and the output matched byte for byte [V].

Results:
1. **1080p (as in the model)**: status 0x1080, NAL=4 — {AUD 6 B, SPS 16 B, PPS 8 B, IDR
   4 716 488 B (I_PCM)}; byte7 decodes correctly (types 9/7/8/5); P-frames are 12 B each
   (AUD+skip); stop: 0x4AC = 4 716 554, 0x4A4 = 0. **The protocol matches.**
2. **4K with the dimension fix**: same NALs, IDR 18 727 208 B; byte7 = 0x29 — the high length
   bits encode correctly. The IDR did not fit the 8 MB bank — the tail spill into bank 1
   worked; when both banks overflow the model writes over them (the overwrite is a consequence
   of synthetic I_PCM, not of the protocol).
3. **The earlier "hangs" are disproven**: the polls wait for bits to **clear** (0xC20.4,
   0xFC0.7, bank.0) and pass immediately on zero; the false positives came from the stand's own
   poll helper. There is exactly one real blocking point — the event wait without an IRQ
   (fix #1).
4. The 0x440|1 path (session restart): the model resets frames/bank/ring — the GOP starts
   over; the semantics match.

## 4. qemu-bench — a real encoder (verified online, not downloaded)

OpenIPC **qemu-bench**: `qemu/hw/misc/hisi-vedu.c` (the "registers + DMA from guest RAM +
ring + IRQ" frame), `hantro-h264.c` + `hantro-h264-inter.c.inc`, `hevc-enc.c`
(**GPL-2.0-or-later**). This is a real H.264/H.265 encoder with no external libraries: the model
parses the guest driver's own SPS/PPS and encodes the slices itself (verified in the file:
`h264_enc_parse_headers`, `h264_pic_slice_cabac/cavlc`, `hevc_enc_slice_data`; guest-RAM reads,
ring writes, IRQ) [V: file existence and call sites verified online on 2026-12-04]. The decision
on downloading it into a separate `sources\` folder is still open; it is only needed for step 3
([roadmap.ru.md](roadmap.md) / [roadmap.md](roadmap.md)).

## 5. The "the emulator records a movie" architecture (WonderLantern, EXPEED 7)

Full recording exists only in WonderLantern zr/z9/z8-qemu (`nikon-z9-wave5.h` +
`nikon-wave5-codec.h`; 2×30 s runs claimed): a static scene → ISP → NV12 surfaces in guest RAM →
the firmware programs the codec via registers → the model reads the YUV from the register
addresses → **host-side encoding** (x264/x265) → the bitstream into guest RAM → IRQ → the
firmware's own muxer and filesystem write the file to the virtual card. The Wave5 registers
themselves are unrelated to our block, but the skeleton "frames at register addresses + IRQ +
a ready counter" is common, and `nikon-wave5-decode.h` is a ready sample of a decoder state
machine with two banks of 32 slots (GPL-2.0-or-later) — a template for a future decoder model.

For the Z50 only step 2 changes: instead of Wave5 — the 0x2407xxxx registers whose protocol the
abaeyens model provides. Port estimate in our style: ~450-550 lines (`nikon-z50-h264.h`), 1-2
days [EST]; the frame — from our resizer into the codec planes (+0.5-1 day). A real encoder
instead of the I_PCM copy — 20-40 h [EST].

## 6. A blocker unrelated to the model

In our QEMU the firmware sits in an error state ("Err" + a dialog), refuses recording and does
not open menus — the cause is unknown, in neither the repositories nor the web. Until it is
fixed, the encoder model cannot be validated in QEMU. That is separate work (step 0 of the
plan) and it serves both directions.

## 7. A decoder model

No public EXPEED 6 decoder model exists anywhere. The "guest bitstream → host decoder (FFmpeg)
→ ready planes into guest RAM → IRQ" trick is proven by WonderLantern (`nikon-wave5-decode.h`)
and ma1co (`bionz_jpeg.c`). If we decide to debug the decoder driver in QEMU — the skeleton is
the same and the register protocol is ours
([decoder-protocol.md](decoder-protocol.md)). Emulator edits are a separate decision that is
still open.
## Provenance

workspace: [`isledovania/2026-12-04-EMULATOR-SOURCES-ITOGI-RU.md`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/isledovania/2026-12-04-EMULATOR-SOURCES-ITOGI-RU.md) (the summary of the emulator-sources research series of 2026-12-04).
