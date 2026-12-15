# CODECSNAP: a read-only stock-firmware codec snapshot before writing the driver

[Русская версия](codec-snap.ru.md)

The spec — Part I §8 of the D1 sub-investigation report (see "Provenance"); a summary here.
**Status: PLANNED** (the app has not been written or run yet; it is step 0 of the whole roadmap —
it closes all three main driver risks before the first codec write).

The model to follow — the NKA probe `lcdref.c` of the on-camera Linux tree (see "Provenance"):
the app reads registers and memory areas and writes `A:\LCDREFxx.BIN` with a
magic/version/header. Our variant: `A:\CODECSNAPxx.BIN`, magic **"CDSC"**, version 1, a header
with counters, a state tag and a timestamp. **Read-only** — no writes of any kind.

## Capture states

One run = one snapshot; snapshots in 5 stock states, each captured **twice in a row**
(~0.5 s apart, to observe the bank swap):
(S0) the stock menu; (S1) playback of a 1080p MOV; (S2) playback of a 4K MOV; (S3) pause;
(S4) after stop (back to the menu).

## Section A: the codec page 0x24070000 (words)

- 0x404, 0x408, 0x440, 0x454, 0x464, 0x480;
- 0x470, 0x474, 0x478, 0x47C, 0x490, 0x494, 0x498, 0x49C (rings/banks; compare S1 vs S3 —
  which ones change);
- 0x4A4, 0x4B0, 0x4B4, 0x4C4, 0x4C8, 0x4B8;
- 0x4F0, 0x4FC, 0xBD0-0xBE0 (5 words), 0xC00, 0xC20, 0xC24, 0xC28 (read-only), 0xC30;
- 0xD08, 0x4D4, 0xE00, 0xE04, 0xE10, 0xFC0;
- the 0x438/0x43C table: for idx = 0x00..0x1F, 0x20..0x3F, 0x40..0x7F — read 0x43C for each
  0x438 (if writing the index is safe [EST: yes — it is an index register]; otherwise only the
  current values of the pair).

## Section B: strobes and clocks

0x04280074-0x0428008C (5 words + a neighbour), 0x04287000, +0x04, +0x10, 0x04281040.

## Section C: EG RAM

0xC1D44748..0xC1D44890 (task/flag/ring with the +0x80/+0x84 indices), the pool 0x119E1D60
(0xC0 bytes), `*(0x119E1E20)` (4 bytes) + the 34 words behind that pointer, the whole
0xC1D44808 ring.

## Section D: the L-layer / LCD DCORE

0x20144100, 0x20144200-0x20144264, 0x20144400-0x2014440C, 0x201444A0-0x201444F4, 0x20144500,
0x20144600/04, 0x20145480/0x20145490.

## Section E (optional, the format proof)

Using the idx from 0xFC0: the bank address from the table (section C provides the addresses) →
dump the first 64 KB of Y and 32 KB of C. Verification: Y should contain the frame image; C —
the 4:2:0 chequer (alternating Cb/Cr lines). Reference plane SHA-256s for comparison are in our
[`fixture/sha256.json`](../fixture/sha256.json) (for the 4K test clip).

## What it delivers

1. Which words of the 0x490/0x494 pairs are addresses (looking like 0x4xxxxxxx-0xDxxxxxxx) vs
   sizes (the pair semantics, risk #2);
2. the full bridge port map from the 0x438/0x43C table;
3. the contents of the 34-word parameter block (risk #3; comparing across the 5 states
   separates constants from pointers);
4. the codec clock bit (comparing 0x04280088 in S0 vs S1 — risk #1);
5. the NV12M format proof (section E);
6. the VDPB bank addresses and their count.

A similar ready-made PC-side observer — `z50_h264_playback.py` (a copy:
[`tools/z50_h264_playback.py`](../tools/z50_h264_playback.py)): it verifies the driver
signatures against EG C 2.60 and reads the H.264 interrupt ring (0xC1D44808 + indices) during
stock playback; verified against the saved image [STATIC].
## Provenance

workspace: [`isledovania/2026-12-04-video-playback/d1-dec-sdk/REPORT-RU.md`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/isledovania/2026-12-04-video-playback/d1-dec-sdk/REPORT-RU.md) (the D1 sub-investigation report, Part I §8); [`линукс/nka/lcdref.c`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/linux-r1-r102/nka/lcdref.c) (the probe the format follows).
