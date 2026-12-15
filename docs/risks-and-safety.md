# Risks and safety: the codec on a live camera

[Русская версия](risks-and-safety.ru.md)

## 1. The three main driver risks (from the research series of 2026-12-04)

1. **Clocks/power under our boot chain.** The exact codec clock bit in the strobe window
   0x04280078-0x0428008C is not statically visible (the candidate is bit 10 of the word
   0x04280088 [HYP]); the Z50 PMU domain of H264 was not found. If the block is unclocked under
   our boot, the start command will never raise an interrupt. Mitigation: CODECSNAP (compare
   page reads before/after the strobes); reading an unclocked block may hang the bus — the
   remedy is to power the camera off.
2. **The semantics of the port map 0x438/0x43C and of the input ring pairs 0x490/0x494**
   (address+size or lo+hi — unknown). If the EG values do not map onto our memory, the decoder
   will write into foreign addresses. Mitigation: first runs on a small frame with CMA-isolated
   buffers + checksum verification ([fixture/sha256.json](../fixture/sha256.json)).
3. **The contents of the 34-word parameter block** `*(0x119E1E20)`: some words may be pointers
   into RTOS work areas (then they must be replaced with ours). Mitigation: capture the block in
   5 stock states and compare (constants vs pointers).

All three are closed by step 0 (CODECSNAP, read-only) before the first codec write.

## 2. Rules for touching the codec on a live camera

- **Never touch the firmware.** Experiments go through RAM only (USB RAM edits, NKA apps from
  the card, Linux modules). The rollback for any RAM write is to power the camera off.
- **Reading the 0x24070000 page is safe** when the clock is on (the stock system and our
  SAPP-replayed strobes provide it). Reading an **unclocked** block may hang the bus — a known
  scenario; remedy: power off. Hence roadmap step 3 starts with strobe reads before/after.
- **Writing codec registers is forbidden** until CODECSNAP. Even a "harmless" index write to
  0x438 changes the device state (which is why walking the 0x438/0x43C table is excluded from
  the first passive measurement).
- Status registers are readable; the ACK (0xC30) and commands (0xC00) are writes — only after
  the snapshot and only from an unloadable Linux module.
- Do not repeat known accidents: a live write of the video-mode table killed a Z5 (external
  case); a RAM_PD write hung our own Z50 (our case). Both are on the z50-sapp forbidden list.
- The codec shares bank memory with the display: the banks 0xDFE00000/0xDFE80000 are already
  used by the L-layer replay and reserved in the DTS — early decoders must take a separate
  CMA region.

## 3. Emulation is not proof

QEMU and host-stand results validate the protocol, not the hardware. Before any transfer to the
camera: repeat the test on a physical Z50 through the stock USB diagnostics (as in STAGE11).
In our QEMU the encoder is deliberately readback-only (after a fabricated-completion incident) —
do not enable "encoding" without an explicit decision.

## 4. What is definitely safe today

- Reading stock RAM over USB (`z50_h264_playback.py` verifies the driver signatures and only
  reads the ring).
- Read-only NKA apps from the card (the lcdref template).
- Decoding downloaded files on a PC (format verification: the STAGE11 SPS parse, the fixture
  plane SHA-256 comparison).
- L-layer tests with a rollback (roadmap steps 1-2): one reboot reverts them.
