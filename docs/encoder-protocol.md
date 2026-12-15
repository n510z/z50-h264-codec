# H.264 encoder (0x24070000): the C 2.60 recording driver protocol

[Русская версия](encoder-protocol.ru.md)

Date of facts: 2026-12-04 (the emulator-sources research series; sub-investigation E2a + a
consolidated check against the decompilation and disassembly). Sources: the decompilation of the `lib/efiutils` and
`services/network` modules of the `z50-eg-stock.bin` image (SHA-256 `57e834fa…d30fc1`, code base
0x10020000), disassembly of the IRQ handler (capstone), and the public `abaeyens/qemu-expeed` model.

Marks: **[STATIC]** — static analysis of our firmware (disassembly/decompilation); **[UNI]** —
executed on a host stand; **[CAM]** — confirmed on the camera; **[HYP]** — hypothesis; **[EST]** — estimate.

## 1. The block and access

- Block **0x24070000, 4 KB of registers**. Both the encoder and the decoder live here; the
  encoder is enabled by register **0x454**, the decoder by **0x464** ([STATIC]).
- All accesses go through two wrappers (module lib/efiutils): read **0x102BED0A**
  (`*(0x24070000+off)`) and write **0x102BF612**. There are **43 consumer functions** in total;
  the full list with offsets: [`tools/xref_codec3.txt`](../tools/xref_codec3.txt) ([STATIC]).
- Interrupt: `int_register_helper(0x6E, 0x102BED12)` in `0x102BED3C`; **0x6E = 110** (GIC INTID),
  which = **SPI 78** + 32 — consistent with the interrupt name table (`78:H264`) that was
  cross-checked against SD 198, USB 204, UART 158/159, Wi-Fi SDIO 201 ([STATIC]).

## 2. Encoder registers (offsets from 0x24070000)

| Offset | Role | Values / notes |
|---|---|---|
| 0xC28 | status | bit 7 SYNC, bit 12 "frame done", bit 15 "end of record", bits 16/17 — ring-empty flags |
| 0xC30 | ACK | writing the read status word back clears the bits |
| 0xC24 | interrupt mask | the firmware writes **0x1FFEB0** (bits 4,5,7,9–20), later 0x80 |
| 0x454 | encoder enable | 1 = start, 2 = stop |
| 0xC00 | command | 0x400 — parameter-load mode; 0x80 — restart; 0x1000 — frame; 0x8000; **0x2000 — stop/finalize** |
| 0x438 / 0x43C | plane descriptor windows | 0x438 = index (even slot — Y, odd — UV; bands 0x40/0x20 — sets), 0x43C = address. Written by `0x102AB2FA` |
| 0x470/0x474, 0x490/0x498 | bitstream bank bases 0/1 | the model falls back 0x470 → 0x490 when empty; the Z50 walks the pairs (0x470/0x474 when flag=1) and (0x490/0x498 when flag=0). Written by `0x102AB374` |
| 0x494 / 0x49C | bank sizes 0/1 | — |
| 0x4A4 | completion-bank flag | status bit 5 selects the bank; read by the task together with 0x4AC |
| 0x4AC | bytes in the current bank at record end | filled by the block on command 0xC00 = 0x2000 |
| 0x4B0/0x4B4 | NAL record ring bases 0/1 | from the context (0x4000 each) |
| 0x4C4/0x4C8 | ring sizes 0/1 | — |
| 0xEA4 | NAL count of the last frame | read by the task on status bit 12 |
| 0xE00 / 0xE04 | coded size | 0xE00 = 0x8000 \| W; 0xE04 = H. Written by the serializer `0x102AAC10` |
| 0xC80 | macroblock count | serializer; restart computes the frame size via 0xD08 (see the decoder doc) |
| 0xE10 | GOP | value & 0xFFF (0 → 30) |
| 0x404 / 0x408 | reference frame base Y/UV | from the session context (every frame) |
| 0x480 | descriptor stride/flags | 16-bit stride \| flag<<29 \| stride2<<14 \| 0x40000000 |
| 0x4F0 | masks of 4 IRQ classes | RMW of bits 0–3 |
| 0x4FC | AXI error status | a write with bit 12 additionally sets bit 15 |
| 0x4B8 | parameter [0x22] before the parameter load | — |
| 0xBD0–0xBE0 | 5 words 0x46,0x45,0x4C,0x53,0x54 = "FELST" | written at start; meaning unknown [HYP] |
| 0xA40–0xA7C, 0xC40–0xC7C, 0xCE0, 0xDDC | the parameter block (see §4) | — |

## 3. Driver functions (addresses in the image)

| Function | Role |
|---|---|
| 0x102BED12 | IRQ handler: `status = *(0x24070C28)` → `*(0x24070C30) = status` (ACK with the same word) → a copy into a 32-word ring at **0xC1D44808** (producer/consumer indices at +0x80/+0x84) → wakes the task (flag `H264EV1` @0xC1D4477C, bit 1) |
| 0x104D5CEA | initialization: 0xC00 ← 0x800, RMW 0x4F0, registers the task callback 0x104D5BB9 |
| 0x104D5BB8 → 0x104D636E | status dispatcher: context type 1 → **decoder 0x104D5842**, type 2 → **encoder 0x104D5356**; after the ACK it rewrites 0xC24 ← 0x80 |
| 0x104D5356 | encoder task: on bit 12 reads 0xEA4 and parses the NAL rings; on bit 15 — 0x4AC/0x4A4; ACK |
| 0x104D5F92 (+ 0x102BF7D0) | record start |
| 0x104D6062 | frame during recording (called on every tick) |
| 0x104D60BA | stop: 0xC00 ← 0x2000 |
| 0x104D5AF8 | restart after parameter change |
| 0x102AAC10 | parameter serializer (~89 writes, every frame) |
| 0x102AB2FA | descriptor windows 0x438/0x43C |
| 0x102AB374 | bank bases/sizes (with a strobe and a poll) |
| 0x102AB4C0 | first frame: 0x440 ← (buffer count)<<12 |

NAL record parsing (0x104D5636–0x104D567C, disassembly): `addr = word(rec+0) | rec[3]<<24`;
`len = word24(rec+4) | (rec[7]&7)<<24`; `type = rec[7]>>3`. That is, an 8-byte record:
**`{addr32; len[23:0]; byte7 = type<<3 | (len>>24)&7}`** — exactly as in the abaeyens model
([STATIC]; reproduced on the stand [UNI]: byte7 0x48/0x38/0x40/0x28 → types 9/7/8/5).

Then the movie layer: the callback `0x10293552` copies 0xC4 bytes of frame metadata (the NAL
table) into the ring at 0xC1D77510 (180 records × 0xC4), and the MOV writer takes (address,
length, type) from there and copies bytes from the rings into the file. No NAL-type filtering
was found.

## 4. Sequences and poll semantics — "wait for the bit to CLEAR"

**Important (a widespread error corrected).** The E2a sub-investigation report first claimed "two infinite
loops: you must set bit 4 in 0xC20 and bit 24 in 0xFC0 or it hangs". Per the decompilation both
loops work the opposite way — they **wait while the busy bit drops on its own**:

```
0x102BF7D0 (record start):  0xC00 ← 0x400;  do { r = *(0x24070C20) } while ((r << 27) < 0);   // wait for bit 4 to CLEAR
0x104D5AF8 (restart):       0xC00 ← 0x80;   do { r = *(0x24070FC0) } while ((r << 24) < 0);   // wait for bit 7 to CLEAR
0x102AB374 (banks):         after writing a base — poll the same register until bit 0 CLEARS
```

A model that answers 0 (passive without env variables, a plain register file) passes all three
polls immediately ([UNI]: the stand run and the byte-for-byte rerun during the consolidated
check). The "hangs"
in the `bench_run.txt` stand log are false positives of the stand's own poll helper, which was
waiting for the bit to be set. The second loop checks **bit 7**, not 24.

The only genuine blocking point: `0x102BF62C` puts the task to sleep in
`nk_evf_wait_or(0xC1D4477C, 1)` until the flag from the interrupt handler. If the model raises
no interrupt, the task sleeps forever. Hence mandatory port fix #1 (see
[emulation-model.md](emulation-model.md)).

The full record-start sequence (per the decompilation):

1. `0x102BF7D0`: 0x4B8 ← param[0x22]; **0xC00 ← 0x400**; poll 0xC20 until bit 4 clears;
   then 34 16-bit parameters: 16 halfwords into 0xA40–0xA7C, 16 into 0xC40–0xC7C, one each
   into 0xCE0 and 0xDDC (these are parameters, not firmware);
2. 0xC00 ← 0x1000; 0x464 ← mode; serializer `0x102AB4C0`: banks + 0x440; "FELST"
   (0xBD0–0xBE0); 0x454 ← 2 (at the end of the start);
3. frames: 0x104D6062 — 0xC00 ← 0x1000; 0x464; 0xC00 ← 0x8000; 0x454 ← 1; wait for the event
   (the flag from the IRQ);
4. stop: 0x104D60BA — 0xC00 ← **0x2000**; the task reads 0x4AC (bytes in the bank) and 0x4A4.

The first-frame handshake (who sets the flag before the first `0x454 ← 1`) is not fully
understood [HYP] — a stand running the real driver code will settle it.

## 5. The macroblock budget (~1.28–1.31 M MB/s)

The measured/derived throughput ceiling of the block is roughly **1.28–1.31 million macroblocks
per second**; the derivation and evidence live in the
[z50-open-gate](https://github.com/n510z/z50-open-gate/blob/main/README.md) repository (open recording modes). Reference points (MB = 16×16 macroblock):

| Mode | MB/frame | fps | MB/s |
|---|---:|---:|---:|
| 1920×1080 (120×68 → 8160 MB) | 8160 | 30 | 0.245 M — ×5 headroom |
| 1920×1080 | 8160 | 120 | 0.978 M — at the edge |
| 3840×2160 (240×136 = 32640 MB) | 32640 | 30 | 0.979 M — within budget |
| 3840×2560 (240×160 = 38400 MB, open gate) | 38400 | 30 | 1.152 M — near the ceiling |

Practical conclusion: 4K30 and open-gate 3:2 30p fit the budget tightly; 1080p120 sits at the
limit; anything demanding noticeably more than ~1.3 M MB/s is out of reach, and no public
emulator reproduces this limit (they all use a host codec or a stub).

## 6. A live 4K30 recording (STAGE11, 2026-11-13) [CAM]

A test on a connected Z50 through the stock USB diagnostics (no firmware change, no MMIO
writes, RAM reads only; the workspace source is listed under "Provenance").

- StartMovieRecord/EndMovieRecord returned 0x2001 (after temporarily setting ApplicationMode
  D1F0=1 + USB LiveView); the recording is confirmed by the completed file and the
  MovieRecordComplete C108 event.
- During recording: the working node list grew 21 → 28; the **encoder queue** (indices
  C1D774BC/C1D774C0) went 0/0 → 16/12 → 0/0. Channel 1, state C18B35B0: **3840×2160, both plane
  strides 3984/3984, second-plane offset 8685312 = 3984×2180** (a buffer with spare lines);
  channel 8 — 3980×2240 (the 3:2 open-gate mode).
- The downloaded file `DSC_0199.MOV` (78 263 359 bytes, SHA-256 `a3f8b6d2…3533e20a8`):
  **3840×2160, 30000/1001 fps, 150 frames, H.264 High@5.1 (profile_idc=100,
  chroma_format_idc=1, 8-bit)**, the decoder identified yuvj420p, all 150 frames decoded;
  container bitrate ≈ 125.1 Mbit/s. The SPS was parsed independently by
  [`tools/stage11_sps.py`](../tools/stage11_sps.py) → [`stage11-sps.json`](../tools/stage11-sps.json).
- Conclusion: channel 1 ↔ state C18B35B0 ↔ format 2/0 ↔ a real 8-bit 4:2:0 H.264 file — a
  confirmed starting point. 4:2:2, 10-bit and HEVC were never exercised (and not disproven).
- The Z50 contains no HEVC/Wave5 markers (INIT_VPU, vdi_allocate_dma_memory, HevcSem0…),
  unlike the Z8/Z9: the cross-check tool [`compare_codec_markers.py`](https://github.com/n510z/z50-firmware-re/blob/main/tools/container/compare_codec_markers.py)
  (canonical copy in the z50-firmware-re repository; the result table —
  [`codec-marker-comparison.json`](https://github.com/n510z/z50-firmware-re/blob/main/tools/container/codec-marker-comparison.json)).
  The Z50 codec is the EXPEED6 block at 0x24070000, not a Wave5.

## 7. What static analysis did not reveal (honest list)

- The meaning of the 34 parameters and of "FELST" — not decoded; they come from the stock RAM
  via a CODECSNAP snapshot.
- The first-frame handshake (see §4).
- Bitrate control / SEI / timing / interlacing — not visible in the analyzed functions
  (exhaustiveness not guaranteed).
- The exact codec IP model — not identified (kinship with the Milbeaut RIBERY is a hypothesis;
  do not build plans on it).
## Provenance

workspace: [`zf-research/STAGE11-RECORDING-HARDWARE-RU.md`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/zf-research/STAGE11-RECORDING-HARDWARE-RU.md) (the STAGE11 live-recording test, 2026-11-13).
