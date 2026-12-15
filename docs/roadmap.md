# Roadmap: from the codec snapshot to "YouTube on the camera"

[Русская версия](roadmap.ru.md)

> Archived December 4 plan. Subsequent tests cover [local MOV files](https://github.com/n510z/z50-linux/blob/main/docs/dec2026/4K-PLAYBACK.md) and [sound](https://github.com/n510z/z50-linux/blob/main/research-2026-12/linux3/docs/31-HANDOFF-Z50-LINUX-AUDIO-CPU-RU.md). YouTube playback remains unverified.

Date: 2026-12-04 (the video-playback research series, parts 0–6 and IV). Every estimate is
marked [EST]. None of this has been run on the camera yet, except facts already verified in
other documents of this repository.

## 0. The "video card" without a GPU

There is no real GPU and there will be none (GEVG without a found doorbell is dead; no
OpenGL/EGL). The "video card" will be the combination of: the **display engine** (the L video
layer with a hardware scaler + GR RGBA layers with alpha) + the **H.264 decoder** (a V4L2
stateful M2M driver) + later a mini-DRM/KMS. The CPU only demuxes the file and decodes audio
(~10% of a core at 720p30 [EST]).

The target stack: GStreamer (`qtdemux → h264parse → v4l2h264dec`) → our own sink element that
takes the physical frame address from the driver and programs it into the L-layer with a VSYNC
flip ([EST]: 300-500 lines of C + 300-600 lines in the kernel, 1-2 weeks). Fallback: mpv
`--hwdec=v4l2m2m-copy --vo=x11` (+13-20% of a core for conversion); `--vo=drm` — only after a
DRM driver exists.

## 1. The steps, in rising-risk order (all reversible: no flash writes, rollback = power off)

| # | Step | What it delivers | Success criterion |
|---|---|---|---|
| 0 | **CODECSNAP** (a read-only NKA app, [codec-snap.md](codec-snap.md)) | every missing constant: the port map, the 34 parameters, bank addresses, the clock bit, the NV12M proof | files captured in 5 states ×2 |
| 1 | A test NV12 picture in the video layer (no codec): a gradient into 0xDFE00000/0xDFE80000, LIDT → 0x00034204 | format and blending verified in one day | the picture is visible under the UI, colors correct |
| 2 | `write /run/lcd-mode rgba bars` | an RGBA UI over the video (a transparent layer) | bars of correct colors |
| 3 | In Linux: read the codec page `peek 0x24070C28 1` and the strobes 0x04280078-88 | the codec is alive under Linux and clocked | meaningful values, not FFFFFFFF |
| 4 | Driver skeleton: DT (`reg = <0x24070000 0x1000>`, `interrupts = <0 78 4>`, CMA), request_irq, 0xC00 = 0x800 | contact with the codec | an interrupt arrives; 0xC20 responds |
| 5 | The first frame: a synthetic 64×64 H.264 (ffmpeg), one bank, the port map from the snapshot | decoding works | bit 20; the Y-plane SHA-256 == the ffmpeg reference (compare like [`fixture/sha256.json`](../fixture/sha256.json)) |
| 6 | A frame queue + display in the L-layer with bank swaps | video under the UI | smooth 30 fps, no tearing |
| 7 | The V4L2 stateful wrapper + GStreamer | standard apps play through the hardware decoder | `v4l2-compliance` pass; `v4l2h264dec` plays a file |
| 8 | A YouTube client (a home server or yt-dlp + QuickJS) and **sound** (in parallel) | "calmly plays YouTube", with sound | smooth 720p H.264 + Opus |

The kernel (for steps 4-7): `CONFIG_MEDIA_SUPPORT`, `VIDEO_DEV`, `V4L2_MEM2MEM_DEV`,
`VIDEOBUF2_CORE`, `VIDEOBUF2_DMA_CONTIG`, `DMA_SHARED_BUFFER`, `DMA_CMA` (64-128 MB); for
sound — `SND`, `SND_SOC`, `SND_SIMPLE_CARD`, `SND_DMAENGINE_PCM`, `DMADEVICES`. All of these
are currently off in our kernel configs.

## 2. YouTube: a browser — no, a client — yes

**Browser — no.** No Chromium/Firefox exists for armel; a google.com page takes 119 s of JS in
WebKitGTK (measured); a YouTube embed times out (measured). VP9/AV1 in software — a slideshow
[EST]. For comparison: a Pi 2 (4×A7 0.9 GHz + NEON) struggles with 360p in a browser; our CPU
is roughly 10-20× weaker at media work [EST].

**A client — yes**, three options:
- **(A) yt-dlp on the camera** — needs a JS runtime for the URL signature; on armel only
  QuickJS is realistic (built from source; no package); 40-110 s to the first frame [EST];
- **(B) a home proxy server** (a PC/phone/Raspberry) — the camera makes one HTTP request for
  direct URLs; 10-25 s [EST]; the most practical path;
- **(C) our own client** in our UI over the same server; same CPU cost as (B).

Public Invidious/Piped instances are nearly dead in 2026 (po_token, IP blocks).

Playback load [EST, arithmetic in Part IV of the series report]: 360p in software ≈ 0.9 of a
core (already achievable); 480p ≈ 1.6 (borderline); 720p/1080p in software — 3.5/7.8 cores —
no; with the hardware decoder 720p ≈ 0.1-0.15 of a core + audio. armel bookworm packages:
mpv 0.35.1, ffmpeg 5.1.9 (h264_v4l2m2m), GStreamer 1.22 (v4l2h264dec) — available;
Chromium/Firefox/quickjs — not.

## 3. Sound — a separate driver

No vendor Linux tree has a sound driver (checked: BSP 4.4.15, GoPro 4.19, Ricoh GRIII, the
mainline pick). The stock SDK has the whole stack: the AUIF block (6 I2S channels), DMA via
HDMAC0, PDM microphones; interrupts AUDIO_IF_0/1 = 135/136. Before writing an ALSA driver we
need read-only stock measurements: the audio block base, the board codec chip (its I2C
address), the clock chain. Estimate [EST]: 2-4 weeks for the I2S path; 1-2 weeks for the
detour via a USB sound card (but the USB port hosts the console; DRD-host needed). Without
sound the video is mute — nothing else depends on audio. AAC in ffmpeg is float (25-50% of a
core [EST]); the integer `aac_fixed` or Opus is cheaper.

## 4. Decisions still open

1. Write and run CODECSNAP (step 0) — recommended first.
2. Download the Nikon Z8 GPL archive (`Z8_v1.00-GPL_sources.tar.xz`) into an isolated folder —
   it may be the first public EXPEED 7 source; for the Z50 chip it is an architectural
   reference only.
3. Enable the media options in the next kernel release (r99).
4. Build QuickJS or use a home proxy (proxy first is recommended).
5. The sound path: start with stock reads (the block base, the I2C codec), decide after.
6. A decoder model in the emulator — optional (requires permission to edit the emulator).
7. Download OpenIPC/qemu-bench — only needed for a real encoder in QEMU
   ([emulation-model.md, §4](emulation-model.md#4-qemu-bench--a-real-encoder-verified-online-not-downloaded)).
