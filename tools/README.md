# tools/ — codec analysis and verification scripts

[Русская версия](README.ru.md)

Scripts that support the codec research in this repository: the host stand that replays the Z50
driver register sequence through the ported encoder model, the USB observer of the codec
interrupt ring during stock playback, the firmware cross-reference builder, and the SPS parser
of the real camera recording.

| File | Purpose | Usage | Dependencies |
|---|---|---|---|
| [`bench_z50.py`](bench_z50.py) | host stand: a 1:1 Python port of the abaeyens encoder model + the Z50 driver sequence (init → start → frames → stop); results in [`../evidence/bench_run.txt`](../evidence/bench_run.txt) | `python -I -B bench_z50.py` | Python standard library |
| [`h264_port.c`](h264_port.c) | C port of the same model without QEMU dependencies (not compiled; kept for future integration) | — | none (a C compiler when building) |
| [`z50_h264_playback.py`](z50_h264_playback.py) | observes the H.264 interrupt queue (0xC1D44808 + indices) during stock movie playback over the USB diagnostics; verifies driver signatures before reading | `python -I -B z50_h264_playback.py --help` | Python standard library; a live camera over stock USB |
| [`stage11_sps.py`](stage11_sps.py) | parses the AVC SPS of the STAGE11 recording independently of decoder pixel-format labels; result in [`stage11-sps.json`](stage11-sps.json) | `python -I stage11_sps.py` | Python standard library; workspace-only input (not included): `stage11-movie-analysis.json` must sit next to the script |
| [`xref_codec3.py`](xref_codec3.py) | lists every caller of the codec register helpers (the 43 functions; result committed as [`xref_codec3.txt`](xref_codec3.txt)) | `python -I -B -X utf8 xref_codec3.py <INDEX.csv> <eg.bin> <out.txt>` | workspace-only dependencies (not included): the `capstone` package, the decompile index CSV and the firmware image `eg.bin` (never published) |

Related files elsewhere in the repository: [`model/expeed6_h264.c`](../model/expeed6_h264.c)
(the ported model), [`fixture/`](../fixture/README.md) (the decode-verification fixture). The
HEVC/Wave5 marker cross-check tool is canonical in the
[z50-firmware-re](https://github.com/n510z/z50-firmware-re/blob/main/README.md) repository
([tools/container/compare_codec_markers.py](https://github.com/n510z/z50-firmware-re/blob/main/tools/container/compare_codec_markers.py)
+ [codec-marker-comparison.json](https://github.com/n510z/z50-firmware-re/blob/main/tools/container/codec-marker-comparison.json)).

## research/ — working scripts of the 2026-12-04 series

The [`research/`](research/README.md) sub-folder holds the supporting scripts of the video-playback research series of 2026-12-04: the cross-check of indirect calls to the codec helpers ([`coord-check/xref_indirect.py`](research/coord-check/xref_indirect.py)), the assembly of the merged series report ([`coord-check/assemble_video.py`](research/coord-check/assemble_video.py)) and the firmware-image parsing helpers used while studying the decoder SDK (`d1-dec-sdk/`: range disassembler, word dumper, 32-bit word and ASCII string search). Dependency: `capstone`; the firmware image is passed as a command-line argument and is never published. The full file table and usage lines are in [research/README.md](research/README.md).

## Provenance

workspace: [`линукс/out/h264-stock-trace`](https://github.com/n510z/z50-linux/tree/main/out/h264-stock-trace) and the 2026-12-04 video-playback research
series (scripts written 2026-11…2026-12); the committed results (`xref_codec3.txt`,
`stage11-sps.json`, `bench_run.txt`) were produced from the workspace copies of the firmware
image and the STAGE11 recording, which are not published here.
