# tools/research — working scripts of the video-playback series of 2026-12-04

[Русская версия](README.ru.md)

Supporting scripts of the video-playback research series of 2026-12-04 on the decoder and vendor solutions: the cross-reference cross-check and the assembly of the merged series report ([`coord-check/`](coord-check/)) and a set of simple firmware-image parsing helpers used while studying the decoder SDK ([`d1-dec-sdk/`](d1-dec-sdk/)). The series conclusions are described in the documents and evidence of this repository — see the map in [`../README.md`](../README.md) (`docs/decoder-protocol`, `docs/vendor-survey`, [`evidence/`](../../evidence/)).

## Files

Inventory source: `FILES.tsv` (path | bytes | date | first comment | non-stdlib imports | flags), generated mechanically.

| File | Bytes | What it does (from its first comment) |
|---|---|---|
| [`coord-check/assemble_video.py`](coord-check/assemble_video.py) | 1 777 | assembles the merged report of the series: head + the reports of the four sub-investigations verbatim |
| [`coord-check/xref_indirect.py`](coord-check/xref_indirect.py) | 1 534 | cross-check: functions that call the codec helpers indirectly (`blx rN` through a register) |
| [`d1-dec-sdk/dis.py`](d1-dec-sdk/dis.py) | 645 | disassembles a range of `z50-eg-stock.bin` (base, start, end, arm/thumb mode) |
| [`d1-dec-sdk/lit.py`](d1-dec-sdk/lit.py) | 557 | dumps words from the firmware image (base, start, count) |
| [`d1-dec-sdk/scanlit.py`](d1-dec-sdk/scanlit.py) | 512 | finds occurrences of a 32-bit little-endian word in the image |
| [`d1-dec-sdk/scanstr.py`](d1-dec-sdk/scanstr.py) | 576 | scans ASCII strings in the image for a pattern |

## How to run

- Dependency: `capstone` (`xref_indirect.py`, `dis.py`); the remaining scripts use only the Python standard library.
- Usage examples from the first comments: `python -I -B -X utf8 assemble_video.py <head.md> <out.md> <base dir>`; `python -I dis.py <bin> <base_hex> <start_hex> <end_hex> <mode arm/thumb>`; `python -I lit.py <bin> <base_hex> <start_hex> <count>`; `python -I scanlit.py <bin> <base_hex> <word_hex>`; `python -I scanstr.py <bin> <base_hex> <pattern>`.
- No hard-coded workstation paths (0 scripts with `USERPATH`): the image and paths are passed as command-line arguments.
- 1 script (`dis.py`) defaults to the image `z50-eg-stock.bin` (flag `FWREF`): the image itself is not and will not be part of the repository.

## Status

Historical research scripts of the 2026-12-04 series, kept as the record of how the series results were obtained; they are not maintained.

## Provenance

The workspace folders of the video-playback series of 2026-12-04 — see the "Provenance" section in [`../README.md`](../README.md).
File dates per `FILES.tsv`: 2026-12-04.
