# Nikon Z50 H.264 codec (EXPEED 6): encoder/decoder protocol

[Русская версия](README.ru.md)

<!-- quick-start -->
**RU**  Модель видеокодера Nikon Z50 показывает, как драйвер подаёт кадры, ждёт ответа и сбрасывает счётчики. Здесь можно воспроизвести четыре сценария обмена без видеокамеры.

**EN**  The Nikon Z50 video encoder model shows how the driver submits frames, waits for responses and resets counters. Replay four scenarios without a camera.

## Проверка на ПК · Check on your PC

| Русский | English |
|---|---|
| Нужен Python 3.12 x64. Оставьте около 3 ГБ свободной памяти. Внешние библиотеки не нужны. | Use 64-bit Python 3.12 with about 3 GB of free RAM. No third-party packages required. |
| `H264-MODEL-PASS` означает, что воспроизведены три ожидаемых зависания опроса, остановка и сброс GOP. MOV не создаётся. | `H264-MODEL-PASS` confirms three expected polling stalls, stop status and GOP reset. This simulation produces no MOV file. |

**Code → Download ZIP** · Распакуйте проект и откройте PowerShell в папке с [reproduce.py](reproduce.py). / Extract the project and open PowerShell in the folder containing [reproduce.py](reproduce.py).

```powershell
py -3.12 -B -X utf8 reproduce.py
```

**RU** · [Модель](docs/emulation-model.ru.md) · [Протокол](docs/encoder-protocol.ru.md) · [Инструменты](tools/README.ru.md)

**EN** · [Model](docs/emulation-model.md) · [Protocol](docs/encoder-protocol.md) · [Tools](tools/README.md)

[Опыты по теме / Related tests (reports in Russian)](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/isledovania/2026-12-04-video-playback/README.md) · [Все 12 серий / All 12 series](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/isledovania/README.md)

<!-- /quick-start -->

> **Update to the early report.** The 2.1 fps figure comes from the early hardware test on December 6–7. After clock setup, submission-to-ready times in two eight-frame tests correspond to 42.1 fps without display. Under Linux on the camera, z50play4k presented 117 frames from a 4K MOV in 5.488 s (21.3 fps) in a short test and 404 in 22.795 s (17.7 fps) in a full pass of the same file. [Measurements and logs](https://github.com/n510z/z50-linux/blob/main/docs/dec2026/4K-PLAYBACK.md)

> **[Support the project](https://donatr.ee/zondst/)** · Development took nearly two months. Your support helps me continue researching the Nikon Z50, test new features on the camera and release updates.

Reverse engineering of the hardware video codec block **0x24070000** in the Nikon Z50
(EXPEED 6 = Socionext Milbeaut M-10V/SC2000A, 2×Cortex-A7, stock C 2.60 firmware on a
T-Kernel base): encoder and decoder registers, interrupts, the NV12M output format, the
zero-copy path from codec memory banks to the display, the public QEMU encoder model that
matches the firmware driver, and a plan for a Linux decoder driver (V4L2 stateful).

> ⚠️ **Safety first.** Everything here was obtained by reading the firmware image,
> decompilation, and measurements on a live camera through the stock USB diagnostics.
> **No codec register writes were ever performed on a live camera from the stock
> environment, and none should be attempted before a CODECSNAP read-only snapshot.**
> Under Linux a test driver (the z50-linux repository) has been running since 2026-12-06 that
> performs the full power, clock, reset and session sequence — see below. All experiments go
> through RAM only;
> the rollback is "power the camera off". See
> [docs/risks-and-safety.md](docs/risks-and-safety.md).

## Status and legend

**Status:** the encoder and decoder protocols were captured by static analysis and confirmed by
live-camera measurements (STAGE11: a real 4K30 recording) and on the host stand; the V4L2
driver and the CODECSNAP app are **not written yet** (PLANNED); from the stock environment only
reads through the stock USB diagnostics were performed on the camera. Since 2026-12-06 a test
bring-up driver under Linux (z50-linux) raises the power, clocks and reset of the codec, uploads
the parameter table and decodes frames: on 2026-12-07 eight consecutive 3840×2160 frames were
obtained on the camera (≈2.1 fps against 29.97 of the stock firmware) —
[z50-linux: h264-decoder-on-camera](https://github.com/n510z/z50-linux/blob/main/docs/h264-decoder-on-camera.md).

| Tag | Meaning |
|---|---|
| `[CAM]` | confirmed on the physical camera (logs, files, photos) |
| `[UNI]` | executed on a host stand / in Unicorn |
| `[STATIC]` | derived from image bytes / disassembly / decompiled C — not executed |
| `[HYP]` | hypothesis, unverified |
| `[EST]` | estimate (effort, performance) |
| `[PLANNED]` | planned, not done |
| `[SDK]` | vendor SDK sources (path:line) |
| `[CODE]` | read in the code/file of an external repository |
| `[W]` | web source |
| `[V]` | re-verified during the consolidated check |
| `[QEMU]` | executed by real firmware code in QEMU |
| `[WEB]` | public web source (URL) |

## Contents

| Document | What it covers |
|---|---|
| [docs/encoder-protocol.md](docs/encoder-protocol.md) | **Encoder**: the C 2.60 recording driver — functions, registers, IRQ 110, poll-loops "wait for clear" semantics, the 8-byte NAL record format, the ~1.28–1.31 M macroblocks/s budget, a live 4K30 recording (STAGE11) |
| [docs/decoder-protocol.md](docs/decoder-protocol.md) | **Decoder**: the stateful protocol, AnnexB in, NV12M out, 43 accessor functions, IRQ = SPI 78, no codec firmware upload, the display L-layer registers |
| [docs/display-video-path.md](docs/display-video-path.md) | **Frame path to the screen**: the display video layer (LCH 0x20144000), zero-copy, what changes in our UI, cross-references to z50-linux |
| [docs/emulation-model.md](docs/emulation-model.md) | **Emulation**: the abaeyens [`expeed6_h264.c`](model/expeed6_h264.c) model + 3 mandatory port fixes, the host stand, qemu-bench (a real encoder), WonderLantern EXPEED 7 |
| [docs/vendor-survey.md](docs/vendor-survey.md) | No ready Linux driver found in the surveyed sources. |
| [docs/codec-snap.md](docs/codec-snap.md) | **CODECSNAP**: the mandatory read-only stock-firmware codec snapshot before writing a driver — sections A–E spec |
| [docs/roadmap.md](docs/roadmap.md) | **Roadmap**: steps 0–8 toward "YouTube on the camera", browser-no/client-yes strategy, sound as a separate driver |
| [docs/risks-and-safety.md](docs/risks-and-safety.md) | **Risks & safety**: the 3 main driver risks, rules for touching the codec on a live camera |
| [docs/archive/](docs/archive/README.md) | archive of the original research reports: verbatim Russian originals and full English translations (addresses, experiment logs, probes) |

## Files

```
model/    expeed6_h264.c        — the abaeyens QEMU encoder model (GPL-2.0-or-later, © Arne Baeyens),
                                  protocol matches the Z50 driver (copy, header untouched)
tools/    bench_z50.py          — host stand: Python port of the model + the Z50 driver sequence
          h264_port.c           — C port of the same model (not compiled; kept for integration)
          z50_h264_playback.py  — USB observer of the H.264 interrupt ring during stock playback
          xref_codec3.py/.txt   — script and result: all 43 firmware functions touching the codec
          stage11_sps.py + stage11-sps.json — SPS parse of a real 4K camera recording
          (the HEVC/Wave5 marker cross-check tool is canonical in the z50-firmware-re repository,
          tools/container/)
fixture/  uhd-ipb.mp4 + sha256.json — a 4K (I/B/P) test clip with per-frame Y/CbCr plane SHA-256 —
                                  the reference for verifying hardware decoding
evidence/ bench_run.txt         — host-stand run log (1080p and 4K, byte-for-byte reproducible)
```

## The essentials, short

- **One block does everything**: 0x24070000 (4 KB of registers) hosts both the encoder and the
  decoder. The encoder is enabled via 0x454, the decoder via 0x464. The interrupt is shared:
  **GIC INTID 110 = SPI 78** → device tree `interrupts = <0 78 4>;` [STATIC].
- **Encoder** ([video recording](docs/encoder-protocol.md)): the firmware serializes ~89
  parameters, feeds frames through the descriptor windows 0x438/0x43C, and picks NALs out of
  the rings 0x4B0/0x4B4 (an 8-byte record `{addr32, len24, byte7 = type<<3 | len>>24}` —
  [STATIC] by disassembly). A real recording: 3840×2160 29.97p H.264 High@5.1, 8-bit 4:2:0,
  ~125 Mbit/s container bitrate (STAGE11) [CAM].
- **Poll loops wait for bits to CLEAR, not set**: all three driver polls wait while the busy
  bit **drops on its own** (0xC20 bit 4, 0xFC0 bit 7, the bank-register bit 0) [STATIC]. The
  widespread claim "two infinite loops that need the bits set" was disproven against the
  decompilation during the consolidated check. A model that answers 0 passes every poll; the
  only genuine blocking point is the event wait if the model raises no interrupt [STATIC],
  verified on the stand [UNI].
- **Decoder** ([playback](docs/decoder-protocol.md)): stateful — the block parses SPS/PPS/slices
  and keeps reference frames itself; the CPU feeds one AnnexB frame at a time. Output is
  YCbCr 4:2:0 8-bit, two planes (NV12M-equivalent), width aligned to 128, lines to 32. If the
  frame matches the screen size, the display scans the codec bank directly (**zero-copy**).
- **No codec firmware upload**: the base 0x24070000 occurs exactly once in the image; the 43
  consumer functions are listed in [`tools/xref_codec3.txt`](tools/xref_codec3.txt); only 34 16-bit parameters are
  written into the block, not a program [STATIC]. This makes a Linux driver much simpler.
- The [December 4 survey](docs/vendor-survey.md) found no ready driver in the sampled trees. Later [custom driver and player tests](https://github.com/n510z/z50-linux/blob/main/docs/dec2026/4K-PLAYBACK.md) ran on the camera.
- **A QEMU encoder model already matches the driver** (IRQ 110, status/ACK, banks, NAL rings):
  [model/expeed6_h264.c](model/expeed6_h264.c) (GPL-2.0-or-later, © Arne Baeyens, Z6II).
  Three fixes are mandatory when porting it
  ([docs/emulation-model.md](docs/emulation-model.md)). It does not really encode (IDR =
  I_PCM frame copy); a real library-free encoder exists in OpenIPC/qemu-bench.
- **YouTube** remains a [proposal](docs/roadmap.md). Local file tests do not verify streaming playback.

## Related repositories

- [z50-open-gate](https://github.com/n510z/z50-open-gate/blob/main/README.md) — open-gate recording modes and the encoder macroblock budget;
- [z50-linux](https://github.com/n510z/z50-linux/blob/main/README.md) — kernel, initramfs, Go UI and the video layer (the `lcd-mode rgba` command);
- [z50-qemu-emulator](https://github.com/n510z/z50-qemu-emulator/blob/main/README.md) — our emulator (the codec is still readback-only);
- [z50-sapp](https://github.com/n510z/z50-sapp/blob/main/README.md) — the SAPP service firmware and brick rescue;
- [z50-firmware-re](https://github.com/n510z/z50-firmware-re/blob/main/README.md) — decompilation, indexes, tools (including the codec-marker cross-check);
- [z50-ghidra](https://github.com/n510z/z50-firmware-re/blob/main/z50-ghidra/README.md) — Ghidra projects, dependencies and search methodology;
- [z50-apps-menu](https://github.com/n510z/z50-apps-menu/blob/main/README.md) — the camera menu engine and running applications from the SD card;
- [z50-cpu-perf](https://github.com/n510z/z50-cpu-perf/blob/main/README.md) — CPU and performance (per-core budgets for video);
- [nikon-research-landscape](https://github.com/n510z/z50-open-gate/blob/main/collection/nikon-research-landscape/README.md) — the external research landscape and local mirrors of external repositories.
- [z50-firmware-reconstruction](https://github.com/n510z/z50-firmware-reconstruction/blob/main/README.md) — a readable C reconstruction of the EG module by verified contracts, the symbol map with evidence classes, the EG-RECON image with self-tests

## Credits

The encoder model — Arne Baeyens (`abaeyens/qemu-expeed`); the "codec on the host" emulator
architecture — WonderLantern z8/z9/zr-qemu; V4L2 driver templates — mainline `coda`, `rcar-vpu`,
`hantro`; the fbdev template `disp8m-fb.c` (Ricoh/Socionext). The real encoder for a future
step — OpenIPC/qemu-bench.

## License and rights

This repository is published under a free license, **GNU GPL v3.0 or later**
(`GPL-3.0-or-later`); the license text is the [LICENSE](LICENSE) file in the
repository root. The license covers the own materials: the documentation, the
evidence tables, the stands and the own tools. Files without their own SPDX
header are covered by the repository license.

Files that carry another license keep it and are not relicensed:

| Files | License | Origin |
| --- | --- | --- |
| [`model/expeed6_h264.c`](model/expeed6_h264.c) (the header is kept) | GPL-2.0-or-later | © 2026 Arne Baeyens, `abaeyens/qemu-expeed` |
| [`tools/h264_port.c`](tools/h264_port.c) — derived from the same model | GPL-2.0-or-later | `abaeyens/qemu-expeed` |

The other third-party parts keep their own licenses (listed above with references
in the corresponding documents). Nikon firmware binaries are never part of this
repository.

Anyone reusing the materials must name this repository and the original
repositories and projects listed in the Credits section.

## Provenance

workspace: [`isledovania/2026-12-04-video-playback`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/isledovania/2026-12-04-video-playback/README.md) (the video-playback and
emulator-sources research series, parts 0–6 and I–IV); [`Z:\proshivka\zf-research\STAGE11-RECORDING-HARDWARE-RU.md`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/zf-research/STAGE11-RECORDING-HARDWARE-RU.md)
(STAGE11); Z:\proshivka\линукс\out\h264-stock-trace\uhd-fixture\ (the fixture); decompilation
and disassembly of the z50-eg-stock.bin image (SHA-256 `57e834fa…d30fc1`).
