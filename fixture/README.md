# Decode-verification test fixture (4K, I/B/P)

[Русская версия](README.ru.md)

A decode-verification fixture for the Z50 H.264 decoder work. This repository publishes the
canonical copy; the [z50-linux](https://github.com/n510z/z50-linux/blob/main/README.md) repository links here instead of
keeping its own copy (it was first prepared in that tree, see "Provenance").

- **uhd-ipb.mp4** — a short 3840×2160 H.264 clip with an I/B/P frame structure (12 frames, PTS
  0…5632, 25 fps). Source SHA-256: `a49685e225eedbd77f5b2f530ac560639e17938b3b1201eb3b135aad483387f0`.
- **sha256.json** — SHA-256 of the **Y** and **CbCr** planes of every frame (as decoded by
  ffmpeg on a PC). This is the reference: once the camera's hardware decoder plays the clip, a
  dump of the VDPB bank planes should produce the same sums (for frames that land in a bank
  whole; account for strides/alignment when comparing).

Purpose: roadmap step 5 ([docs/roadmap.md](../docs/roadmap.md)) — the "first frame" and the
bit-exact decode verification; also CODECSNAP section E
([docs/codec-snap.md](../docs/codec-snap.md)).

## Provenance of uhd-ipb.mp4 (what this file is)

Not a camera recording and not third-party footage — a locally prepared test clip:

- The H.264 stream carries the encoder string **"x264 - core 165 … http://www.videolan.org/x264.html"
  with the standard ffmpeg/libx264 option set** (threads=2, ref=2, cabac=1…) in its SPS/SEI —
  visible in the first bytes of the file with any H.264 parser or a hex dump. The container is
  isom/avc1 written by the ffmpeg MP4 muxer; 12 frames at an exact 25 fps (PTS step 512 in the
  default 1/12800 timebase — a muxer default, not a camera timing).
- Content is synthetic (a generated test pattern), prepared on 2026-12-05 together with the
  `sha256.json` reference for the decode-verification work. The exact generator command was not
  preserved in the research notes (the input filter is an unverified assumption; the encoder
  evidence above is read from the file itself).

To regenerate an equivalent clip (the command that produced this exact file was not kept; the
published file and `sha256.json` remain the reference):

```bash
ffmpeg -f lavfi -i testsrc2=size=3840x2160:rate=25 -frames:v 12 \
  -c:v libx264 -pix_fmt yuv420p -profile:v high -g 6 -bf 2 uhd-ipb.mp4
# then recompute the per-frame plane sums into sha256.json
```

The file is small synthetic test data (96 454 bytes), not firmware and not a stock Nikon image.
