# D4: userspace playback stack, audio and the "video card" for Z50 (Linux 6.1, armel)

[Русская версия](d4-userspace-report.ru.md)

> Archival document. Original: [`Z:\proshivka\isledovania\2026-12-04-video-playback\d4-userspace\REPORT-RU.md`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/isledovania/2026-12-04-video-playback/d4-userspace/REPORT-RU.md), 2026-12-04.


**Date:** 2026-12-04. Assistant D4 (userspace stack, audio, the "video card" concept, web).
**Owner's question:** is it possible to "bring up a video card" that would calmly play YouTube and the like under Linux on the Z50; what stack is realistic on 2xA7@400 soft-float without NEON, given a hardware H.264 decoder (0x24070000, task D1) and the JDS DISP display engine with a video layer.

**Nothing was executed on the camera, nothing was flashed or downloaded; only reading of local files and the web.**

Tags: **[CAM]** camera/measurements, **[CODE]** our code/configs, **[SDK]** vendor sources (path+line), **[WEB]** web (URL, full list in [LINKS.md](d4-userspace-links.md)), **[HYP]** hypothesis/estimate (with arithmetic). Packages and sizes — PACKAGES-armel-bookworm.md (document not included).

The baseline is taken from previous research series (not revisited): 2xA7 r0p5 @400 MHz, no FPU/NEON, no L2, memcpy 398 MB/s [CAM]; google.com in WebKitGTK: browser start 47 s, network+TLS 11 s, HTML/JS 119 s [CAM]; at idle ~205 % of the 200 % CPU are busy [CAM]; SD 3-5.5 MB/s [CAM]; YouTube-embed in WebKit → `Z50-WEB-FAIL playback timeout` [CAM]; display: L layer YCbCr422 RP 8bit (YYUV) / YCbCr420 RP 8bit (IFMT 0/4, `im_disp.h:116-125`), GR layers RGBA/RGB565 (IFMT 0/3, `im_disp.h:278-284`), hardware scaling, alpha, sprites, RPGEN register shadowing on VSYNC [SDK/CAM]; LCD instance 0x20144000 (DCORE 0x20145xxx, OSD0 0x20146xxx), scan-out 0xDFC00000 [CAM].

---

## §0. Short answers

| Question | Answer |
|---|---|
| "Bring up a video card" | Yes, partially and without a GPU: (1) the **video plane** — the JDS DISP L layer accepts YCbCr420/422 directly with hardware scaling: H.264 decoder → buffer in DDR → 2 register writes → picture on screen without a single pixel on the CPU. (2) **2D acceleration of the UI** — a GR layer RGBA8888 (removes our conversion, −40-50 % load) + 10 sprites + alpha. A full "GPU stack" (OpenGL/EGL) is impossible — there is neither a GPU nor a GL driver; GEVG (OpenVG) without a found doorbell is dead. A realistic "video card" = display engine + V4L2 M2M decoder + (later) mini-DRM/KMS |
| YouTube in a browser (youtube.com in WebKitGTK) | **No.** google.com — 119 s of JS on an empty page [CAM]; youtube.com is an order of magnitude heavier; VP9/AV1 software decode 1-3 fps [HYP]; embed already fails (`Z50-WEB-FAIL` [CAM]) |
| YouTube "as something to watch" | **Yes, in a browser-free combo:** yt-dlp (or a proxy server at home) + mpv/GStreamer; 360p avc1 is realistic even in software (~1-1.3 cores [HYP]); 720p/1080p/4K only via the hardware decoder (D1) + video plane. "First frame": 10-25 s via a proxy, 40-110 s with yt-dlp on the camera [HYP, §2] |
| Audio | It is absent under Linux; in stock firmware the path is I2S via the AUIF audio block (6 channels, HDMAC0 IDREQ 0/1) + PDM; there is no Linux driver in any accessible tree (checked: BSP 4.4.15, GoPro 4.19, Ricoh GRIII). Order: ALSA SoC (simple-card + I2S + board codec) or an external USB sound card (OTG host). Estimate [HYP]: 2-4 weeks and 1-2 weeks respectively (§3) |
| What to choose for local MP4 (criterion: 1080p30/4K30 at CPU < 50 % of a core) | Only the **D1 driver (V4L2 stateful M2M) + GStreamer `v4l2h264dec`** (or mpv `--hwdec=v4l2m2m-copy`) + output to the L layer. Without the decoder the criterion is unreachable: 1080p30 in software = ~7.8 cores [HYP, §1.4] |
| What is missing on armel | Chromium/Firefox/Midori/Qt6-WebEngine, quickjs, deno/node (armhf ABI); mpv/ffmpeg/GStreamer/weston/libdrm2 — present (§5) |

---

## §1. The userspace stack with a V4L2 stateful H.264 M2M decoder (armel, no NEON)

### 1.1 Userspace-side requirements on the driver (for D1)

The stateful API (docs.kernel.org `dev-decoder.html` [WEB]) is the simplest contract for our decoder, because stream parsing, reference frames and reordering are done by the **driver**, while userspace simply "feeds the byte stream":

- **OUTPUT queue**: `V4L2_PIX_FMT_H264` (Annex-B byte stream; our driver may accept AVCC and convert it itself), decode order, buffers from CMA (contiguous, see §5).
- **CAPTURE queue**: decoded frames in presentation order; format at the driver's choice — **NV12** (420 semiplanar) or **NV16/YUYV** (422). mmap of CAPTURE buffers is allowed by the standard; dmabuf export (`VIDIOC_EXPBUF`) is needed for zero-copy to the display.
- Mandatory minimum: `REQBUFS/QBUF/DQBUF/STREAMON/OFF`, `G/S_FMT`, `VIDIOC_DECODER_CMD` (drain), `V4L2_EVENT_SOURCE_CHANGE` (resolution change), control `V4L2_CID_MIN_BUFFERS_FOR_CAPTURE`.
- Requirements specific to our hardware: the decoder writes frames into two planes Y/C (per the SDK stack: branches pass Y and C addresses, `h264_decode.c`, `h264_decode_display_image` line 2815) → an NV12/NV16 semiplanar output is consistent with that. **Open question at the display interface:** the L layer declares "YCbCr420 RP 8bit" / "YCbCr422 RP 8bit" (packed RP formats, `im_disp.h:116-125`); it must be checked on hardware whether LIDT accepts a semiplanar layout (separate Y and C addresses) or requires packed. If packed only, the simplest for the D1 driver is to emit a YYUV-compatible format, or to enable NV12 via IFMT 4 and check visually. That is one register read/write, not development.

### 1.2 GStreamer (bookworm armel has everything needed)

`gst-inspect-1.0 v4l2h264dec` — an element from `gstreamer1.0-plugins-good` 1.22.0 (present in armel; dependencies include libv4l [WEB]). Requirements: a /dev/videoX whose m2m formats include `V4L2_PIX_FMT_H264` on the input — otherwise the element simply does not register (probe at startup). Output — whatever our driver enumerates via `ENUM_FMT` (NV12/NV16). Ranking: hw elements register with a rank of at least `GST_RANK_PRIMARY` and playbin picks them instead of `avdec_h264` automatically [HYP — verify on the camera with `gst-inspect-1.0` once the driver exists; the rank line is visible in the output].

A working "file from the card → screen" pipeline:

```
filesrc location=/sd/video.mp4 ! qtdemux name=d \
  d.video_0 ! h264parse ! v4l2h264dec ! <our-sink> \
  d.audio_0 ! aacparse ! <integer AAC decoder> ! audioconvert ! alsasink
```

- `h264parse` — mandatory (Annex-B, feeds correct units to the driver), purely software, ~1-2 % of a core [HYP].
- `queue2` between the demuxer and the decoder — smoothing over the slow SD (3-5.5 MB/s is enough: 1080p H.264 ~ 4-8 Mbit/s = 0.5-1 MB/s; 4K30 from the camera ~ 25-45 Mbit/s = 3-5.5 MB/s — **right at the card's speed limit** [HYP; arithmetic against card measurements]).
- Frame output — three options, in decreasing CPU cost:
  1. **Our own sink (recommended)**: accepts `video/x-raw(memory:DMABuf)` from `v4l2h264dec`, obtains the physical address of the dmabuf via our kernel char driver (the driver does `dma_buf_get` + sgtable; buffers are contiguous from CMA), writes the address into `LSA`/`GRSA0` (0x2014xxxx) and triggers `RPGEN 0x20145224` — the shadow is loaded on VSYNC, no tearing. Volume: a userspace element of ~300-500 lines of C + a kernel wrapper of ~300-600 lines (an ioctl "give me the phys addr for this dmabuf-fd" + waiting for VSYNC). Estimate [HYP]: 1-2 weeks for a decent version. The "no code at all" alternative: write the addresses directly from Go via /dev/mem (we already do exactly that for the OSD) — days, but without VSYNC synchronization ([HYP] tearing is possible; cured by polling `INTF.VF 0x20145214`).
  2. **`kmssink`** (gst-plugins-bad 1.22.0, dep libdrm2 [WEB]) — the standard path, zero userspace code of ours, but it requires a DRM/KMS driver in the kernel (option (b) of §4).
  3. **`ximagesink`/`xvimagesink`** (our X is a software Xvfb; there is no Xv): NV12→BGR32 conversion in swscale ~6-10 cycles/pixel [HYP] → 480p30 ≈ 13-20 % of a core + our Go BGRA→YYUV conversion 8-13 % [CAM-derived] → double conversion ~25-35 % of a core while the "show the picture" problem is already solved. Fine as a first test, not as the target path.

### 1.3 mpv

- mpv 0.35.1 is present in bookworm armel [WEB].
- `--hwdec=v4l2m2m` (without -copy) produces drm-prime frames — displaying them requires EGL/GPU interop, which we do not have. The working GL-free option: **`--hwdec=v4l2m2m-copy --vo=x11`** — decode in hardware, copy of the frame into RAM (the batch path; at 480p this is ~0.7 MB/frame × 30 = 21 MB/s ≈ 5 % of a core on memcpy [HYP: 21/398]), then software scaling/conversion in swscale (the same 13-20 % of a core [HYP]) [WEB: radxa docs, mpv manual].
- `--vo=drm` — works without a GPU (manual: "Does not support hardware acceleration", i.e. rendering is software onto KMS planes) [WEB], but requires a DRM driver (ours has `CONFIG_DRM` disabled) — opens up after §4(b). This is the cheapest "mpv without X at all" path.
- `--vo=x11` — the only one working today: software scaling+conversion on the CPU (see above); `--profile=sw-fast` trades quality for speed (the manual recommends it for x11 [WEB]).
- Our own `--vo=` — possible (mpv allows vo plugins), but that is C work against the mpv API; economically worse than our own GStreamer sink, since we need the GStreamer chain for WebKit anyway.
- mpv Lua scripts: the built-in ytdl hook (scripts/ytdl_hook.lua) invokes yt-dlp — works for us too, minus the python start on the camera (see §2.3).

### 1.4 ffmpeg

- ffmpeg 5.1.9 (bookworm armel): `h264_v4l2m2m` is enabled in the build automatically — in the 5.1 configure, `v4l2_m2m` is part of `HWACCEL_AUTODETECT_LIBRARY_LIST` with the dependency `linux_videodev2_h` [WEB]. Check on the camera: `ffmpeg -decoders | grep v4l2m2m`.
- Usage: `ffmpeg -hwaccel v4l2m2m -c:v h264_v4l2m2m -i file.mp4 -f null -` for a test; ffplay is no good as a player (no audio device, and a heavy SDL output).
- Comparison for "play a local MP4":

| Criterion | ffmpeg CLI | mpv | GStreamer |
|---|---|---|---|
| 1080p30/4K30 H.264 at CPU < 50 % of one core | only with v4l2m2m | only with v4l2m2m(-copy) | only with v4l2h264dec |
| Output without extra conversions | no (the CLI is not about display) | `--vo=drm` (after DRM) or x11 (+13-20 %) | our own sink (0 %) / kmssink (0 %, after DRM) |
| Control/integration with our UI | none | lua, good | gst- API from Go via cgo or a separate gst-launch process [HYP] |
| Verdict | test tool | player for "watch a file" | the target stack for integration and for WebKit |

The arithmetic of "why it is impossible without the decoder" (all [HYP]; a model of ~50 cycles/pixel for Main Profile in plain C on a scalar A7; consistent with the L2 budget of ~5.4 Mpixel/s and with the NEON gaps of ffmpeg on ARMv7 [WEB issue 24871]):

| Resolution | Mpixel/s at 30 fps | Cycles/s | Load (a 400 MHz core = 1) | Verdict for 30 fps |
|---|---|---|---|---|
| 640x360 | 6.9 | ~345 MHz | ~0.86 cores | achievable, but eats almost a core |
| 854x480 | 12.4 | ~620 MHz | ~1.55 cores | both cores almost entirely, slideshow with any post-processing |
| 1280x720 | 27.6 | ~1380 MHz | ~3.5 cores | no |
| 1920x1080 | 62.2 | ~3100 MHz | ~7.8 cores | no |
| 3840x2160 | 249 | ~12 400 MHz | ~31 cores | no (decoder only; 4K30 is a claimed capability of the SC2000 family [SDK/WEB Socionext]) |

With the decoder: the CPU keeps demux (~2-5 % [HYP]) + parse (~2 %) + audio (§3) + output (0 % with our own sink/kmssink) → ~10 % of a core; the "< 50 %" criterion is met with margin.

### 1.5 The audio part of the stack (the userspace view)

- AAC-LC in ffmpeg is a float decoder; on soft-float that is 25-50 % of a core at 48 kHz stereo [HYP, L2; cheap to measure on the camera]. The ffmpeg build contains the integer `aac_fixed` (in the 5.1 configure: `aac_fixed_decoder_select=...` [WEB]) — choosing it (`-c:a aac_fixed`) or the `libfdk` class of decoders makes no sense.
- The native opus decoder of ffmpeg is fixed-point/integer [HYP from the code structure; verify `-c:a opus` on the camera], ~10-25 MHz [HYP]. For YouTube choose the Opus track deliberately (`yt-dlp -f 'bestaudio[ext=opus]'`).
- The stock SDK has a software AAC decoder (a wrapper over the `aacdecoder.h` library, API `BF_AudioAAC_Dec_Init/Process`, buffer-to-buffer): `mv10\sources\m10v_ca7_rtos\target\cpu_tkernel\basefw\fj\audio\src\audio_aac_dec.c` (273 lines, zero float in this wrapper; the library itself is present in the SDK only as the header `fj\audio\aac\include\aacdecoder.h` — no sources, license to be clarified) [SDK]. This is the fallback "AAC without float" option, but the float/int status of the library is unknown — a question for D1 together with the hardware audio.

---

## §2. YouTube and web video — an honest engineering assessment

### 2.1 The "browser" path (WebKitGTK) — no

- WebKitGTK in bookworm armel is 2.50.6, media backend GStreamer (hard-depends on gstreamer base+good, recommends bad+libav [WEB]) → `<video>` goes through playbin/decodebin: if `v4l2h264dec` appears, WebKit will be able to auto-plug it for H.264 (`avc1`); **MSE has long been enabled in WebKitGTK** (upstreamed in 2.18-2.20, 2017 [WEB]) → DASH avc1 fragments are technically decodable.
- But: (1) YouTube serves VP9/AV1 to browsers by default; H.264 only via UA/capability spoofing (h264ify-class tricks), and that is not guaranteed; VP9 software decode on our hardware is 2.5-3 fps at 720p [HYP: 2-3x the per-pixel cost of H.264 from §1.4]; (2) the youtube.com page (Polymer, ES modules, web components) is many times heavier than google.com in JS/DOM terms [HYP] — with our 119 s on google.com [CAM] that is minutes per action; (3) an actual measurement: YouTube-embed already fails on timeout (`Z50-WEB-FAIL playback timeout` [CAM]).
- Conclusion: youtube.com in WebKitGTK on 2xA7@400 without NEON is unrealistic. Even the ideal variant (WebKit + MSE + v4l2h264dec + avc1) will drown in JS before the player starts.

### 2.2 A browser-free client — yes (three options)

2026 context: public Invidious/Piped instances are practically dead (po_token/YouTube attestation, IP blocks; the list of public Invidious instances has shrunk to ~3, the project recommends self-hosting; Piped has the issue "Is Piped dead? Answer: yes" [WEB]). Working schemes are "a client from your own IP" (yt-dlp) or "your own server on a home/phone IP".

**Option A: yt-dlp right on the camera + mpv.**
- yt-dlp: pip version 2026.11.23 (the bookworm one, 2023.03.04, is stale [WEB]). Since 2025/2026, yt-dlp for YouTube requires an external JS runtime (`yt-dlp-ejs`; deno/node/bun/quickjs, only deno enabled by default; the built-in jsinterp is no longer used for YouTube [WEB]).
- On armel: deno — no (builds only x86_64/aarch64); node — the official armv7l binaries are built for the armhf ABI (SIGILL on load for us) [HYP re the ABI; verified that armhf does not execute on our hardware]. The realistic runtime is **QuickJS**: clean C99, cross-builds to armel in minutes, ~1-2 MB, enabled in yt-dlp via `--js-runtimes quickjs`.
- Cost on our CPU [HYP, arithmetic below]: python3 start 3-6 s + import yt-dlp 5-15 s + network/parsing the watchpage 10-40 s + the QuickJS n-sig task 2-10 s → **30-90 s to a ready URL**; then mpv start 5-15 s + buffering 2-8 s → **"video opened → first frame" ≈ 40-110 s**.
- Risk: YouTube breaks the extractors every few weeks-months; the camera must be able to update the pip package (SD/Wi-Fi).

**Option B: a proxy server at home (PC/phone/Raspberry).**
- On the server: yt-dlp as a mini-API (the Lynn's-API class of solutions, a "youtube-dl proxy") or self-hosted Invidious (works on your own home IP [WEB]). The camera makes a single HTTP request "give me the direct URLs for this videoId" (1-3 s over Wi-Fi), then mpv/gst-launch.
- "First frame" ≈ **10-25 s** [HYP: 1-3 s HTTP + 5-15 s mpv start at 400 MHz + 2-8 s buffering]. Zero JS on the camera. This is the most practical path.
- Limitation: works only at home/on the LAN (or through a tunnel).

**Option C: the "native client" class (a NewPipe/GrayJay analog).** Our own Go client inside our UI: list/search via the Invidious API of our own instance, the player being an mpv process. In CPU terms = option B; in effort terms = our UI (existing) + an API client (days).

**CPU load during playback (outside URL extraction)** — the same for A/B/C:

| Component | 360p30 avc1 | 480p30 avc1 | 720p30 (after the D1 decoder) |
|---|---|---|---|
| Video decode | ~0.86 cores (software, §1.4) | ~1.55 cores | ~0.05-0.1 cores (demux+parse) |
| Opus audio (fixed) | ~0.03 cores [HYP] | ~0.03 | ~0.03 |
| Output: our own sink/L layer | 0 | 0 | 0 |
| Output: X11 conversion | +0.13-0.2 | +0.13-0.2 | +0.13-0.2 |
| **Total (target path)** | **~0.9 cores** | ~1.6 (on the edge) | **~0.15 cores** |

Network: 360p+opus ≈ 0.8-1.2 Mbit/s ≈ 150 KB/s — both the SD (3 MB/s) and Wi-Fi cope (DNS/HTTP work [CAM]; the actual Wi-Fi throughput was not measured [HYP: 2-10 Mbit/s]); 720p ≈ 2.5-4 Mbit/s — they cope; 4K from the card — at the 3-5.5 MB/s limit [HYP].

### 2.3 Analogues (real weak devices) and the conclusion for the Z50

| Platform | CPU | NEON | YouTube in a browser | Via yt-dlp/mpv |
|---|---|---|---|---|
| Pi 1/Zero | 1x ARM11 @0.7-1 GHz, VFPv2 | no | does not work (forum consensus [WEB]) | 1080p30 only in hardware (OpenMAX/omxplayer); 480p software decode — slideshow [WEB/HYP] |
| Pi 2 | 4xA7 @900, VFPv4 | yes | Chromium: 360p tolerable, 480p with effort, 720p slideshow [WEB forums] | hw (MMAL) up to 1080p; h264ify-class trickery |
| Pi 3 | 4xA53 @1.2 | yes | Chromium+h264ify: 480p OK, 720p on the edge [WEB] | hw 1080p |
| Pi 4 (2 GB) | 4xA72 @1.5 | yes | 480p stable, 720p60 lags; with h264ify 360p/480p without lags [WEB forum t=380965] | hw 1080p/4K (HEVC) |
| **Z50 (ours)** | 2xA7 @400, **no NEON, no L2** | **no** | **no** (§2.1) | 360p in software ~0.9 cores; 720p+ only with the hardware decoder |

Numerical scale: our CPU = 800/3600 ≈ 0.22 DMIPS of the Pi 2, and without NEON it is another 2-5x slower on media loops [HYP] → ≈ **0.05-0.1 of the Pi 2 in media terms**. That is, even "360p in Chromium like on the Pi 2" is unavailable to us; but "360p in mpv/GStreamer" is available, because decoding at 30 fps fits into ~0.9 cores (§1.4), whereas the Chromium path would eat the rest on JS/rendering.

**Overall conclusion of §2:** "calmly playing YouTube" in the browser sense — no, and there will be no such thing without an overclocking miracle; in the sense of "watching YouTube video with sound" — yes: the proxy scheme (B/C) gives 360p right away, 720p/1080p after the D1 hardware decoder + video plane; "first frame" 10-25 s (proxy) versus 40-110 s (yt-dlp on the camera) [HYP].

---

## §3. Audio — what it takes to make it appear

### 3.1 What is known about the audio path (locally, without RE)

| Fact | Source |
|---|---|
| RTOS SDK: the audio stack is entirely in `fj\audio\` (17 headers + 15 sources): AUIF (6 channels CH0..CH5), API `BF_Audio_Auif_Set_I2sIn_Config/Set_I2sOut_Config`, DMA in/out modes, capture, PDM (digital microphone), buzzer, WAV, AAC encoder-decoder | [SDK] `m10v_ca7_rtos\target\cpu_tkernel\basefw\fj\audio\include\audio_auif.h` (lines 21-46: channels, formats), `audio.h`, `audio_pdm.h` |
| Registers: AUIDLR/AUODLR (FIFO input/output), addresses are produced by the functions `Dd_Audio_Get_Addr_Reg_AUIDLR/AUODLR`; DMA — HDMAC0 with requests `D_DD_HDMAC0_IS_IDREQ_0/1` | [SDK] `MILB_API\include\dd_audio.h:1192,1274` (Dd_HDMAC0_Input/Output_Audio_Async examples) |
| Low-level driver: `dd_audio.h` (the full DD API), `dd_slimbus.h` (Slimbus exists in the chip; unlikely used in the Z50) | [SDK] `MILB_API\include\` |
| Interrupts: **AUDIO_IF_0 = 135, AUDIO_IF_1 = 136** (only 2 named in the IRQ table while the SDK has 6 channels — the numberings do not map directly) | [CODE] `mv10\evidence\irq-name-table-z50-z6-z30.txt:115-116` |
| Audio clocks: "Audio = PLL864/125 × {96,98,128}" (the exact coding scheme not deciphered — to be recorded for CLKPROBE) | [SDK] `dd_top.h:37-46` |
| **There is no Linux driver anywhere in the accessible trees**: BSP 4.4.15 — no `sound` directory at all (arch/drivers/include/fs); GoPro 4.19.124 — `sound/soc/` exists, but there are no `socionext/fujitsu/milbeaut` directories; Ricoh GRIII 1.21.2 — no `sound` directory; the mainline dump — a picked-list without sound. The Milbeaut ASoC driver is not merged in the mainline kernel | [SDK] verified with ls/grep over the named trees |
| The hardware AAC in the SDK is not hardware but a software library (see §1.5); the question of its float/fixed status is for D1 | [SDK] `fj\audio\src\audio_aac_dec.c` |

### 3.2 Two paths and their cost

1. **ALSA SoC on the stock I2S (the right path):** write a platform driver (parts: an AUIF regmap + dmaengine PCM over HDMAC/XDMAC + a DAI) + `snd-soc-simple-card` + the board codec. Unknowns that must be obtained: (a) the MMIO base of the audio block (no literal in the SDK headers; look in the EG: HDMAC0 calls with IDREQ 0/1 and AUIDLR configs — a question for the assistants on stock firmware/disassembly); (a2) the codec on the board (the camera has a speaker/operating sounds) — its I2C address and chip: capture an I2C trace in stock firmware while sound plays (a u0/LCDSNAP-class method) or find codec-driver names in the decompiled code; (b) the clock chain (CLKPROBE reading of the PLL stops, `PLLCNT1` bits DPLxxST, and pages 0x04280070-88 before/after sound in stock firmware). Estimate [HYP]: **2-4 weeks** to a working `speaker-test` once the codec is found (if the codec is a standard one — one of the mainline drivers; if vendor-specific — +1-2 weeks for its driver).
2. **An external USB sound card (quick workaround):** switch DWC3 to host mode (DRD), supply VBUS, `snd-usb-audio` — a ready-made driver. Estimate [HYP]: **1-2 weeks**; questions: the DRD role of the port is currently gadget on ours (the ttyGS0 console will break for the duration of the experiment), VBUS power (does the EX MCU drive it), a physical OTG adapter. Good as an audio demonstration and for pipeline tests until I2S is ready.
3. **Not sound:** the `f_uac1` gadget makes the camera a USB sound card **for a PC** — it does not give sound on the camera itself; do not confuse the two.

Practical order: (1) reads in stock firmware (block base, I2C codec, clocks — all read-only), (2) in parallel a USB-host experiment for "sound in general", (3) the ALSA I2S port as the target. Without audio the YouTube combo works silently — everything else (decode/output) does not depend on audio.

---

## §4. The "video card" concept for our UI (3 options, no GPU)

There will not, and cannot, be a GPU stack (OpenGL/EGL/GLSL) on our hardware. The "video card" is the combination: **the JDS DISP display engine (an L video layer with hardware scaling + GR RGBA layers with alpha/sprites + CSC + RPGEN flip) + the H.264 decoder (D1) + (optional) mini-DRM**. Three architecture options:

### (a) fbdev + a "video plane" ioctl (modeled on Ricoh `disp8m-fb.c`)

- The idea: a simple fbdev driver (OSD = ARGB8888/RGB565 — as on the GR III: IFMT=0, stride ×4, `GRIPO=0x03000102` [SDK disp8m-fb.c:95-108,357-384]) + 1-2 ioctls: "put buffer X into the L layer" (physical address + format + scaling), "wait for VSYNC" (IRQ 143/SPI 111 or polling `INTF.VF`).
- What it gives: our Go UI writes RGBA straight into the fb (the BGRA→YYUV conversion disappears — already proven by a register read with `lcd-mode rgba` [CODE: lcd_diagnostic_linux.go:85-101]); GStreamer plugs in via our sink ioctl; mpv can be driven through the fbdev path of a custom script [HYP].
- Effort/risk [HYP]: ~800-1200 lines of kernel code, 1-2 sessions, low-to-medium risk (the fbdev API is stable, everything is already done via /dev/mem — this is the same thing, but with control from the kernel). Downside: fbdev is a dead end for mpv/kmssink (mpv cannot do fbdev), and it does not provide several planes for third-party applications.

### (b) A full-fledged mini-DRM/KMS with 2 planes

- The idea: a DRM driver on `drm_simple_kms_helper` + `drm_atomic_helper` + GEM CMA (`drm_gem_cma_helper`), primary plane = GR0 (RGBA dumb buffers), overlay plane = the L layer (NV12/NV16, without dumb — our CMA allocator), vblank IRQ from SPI 111, connector = a fixed "LCD 720x480". An atomic commit = writing GRSA/LSA + RPGEN.
- What it gives userspace **with ready-made armel packages**: `mpv --vo=drm` (manual: software rendering without a GPU [WEB]), GStreamer `kmssink` (plugins-bad [WEB]), Weston with the pixman renderer (weston 10.0.1 in armel [WEB]), Xorg modesetting (part of xserver-xorg-core; without glamor — software [HYP]). This is a "real video card" in the sense of standard APIs.
- What to implement in the 6.1 kernel: a device node; the component protocol is not needed (a single platform device); the main difficulty will be removing/bypassing our current pokes via /dev/mem (the Go UI moves to dumb buffers), a CMA region for the decoder (see §5), and coexistence with the LCD replay at boot (we keep the replay, DRM takes over the already-brought-up engine). Package requirements: libdrm2/libdrm-dev are present in armel [WEB].
- Effort/risk [HYP]: 2-4 weeks of kernel work (the atomic path with two planes + vblank), medium risk; the main technical risk is the L layer as a DRM plane with the NV12 format (if the hardware does not accept semiplanar, the plane becomes unavailable → see the open question of §1.1) and compatibility with our resident scan-out 0xDFC00000.

### (c) Stay on Xvfb+Go conversion and add only the video plane

- The idea: change nothing in the UI; add a "video plane" mode to Go (or to our kernel char device): when the player starts, point the L layer at the physical address of a buffer with frames (NV12/YYUV) + format + scaling; OSD0 keeps showing the Xvfb frame on top (GR on top of L — the stock firmware's normal configuration: main=YCC, OSD=RGBA [SDK im_disp.h:5366,5636]).
- What it gives: already today (before the D1 decoder) one can push an ffmpeg-generated YYUV/NV12 buffer into the video plane and see software video in the hardware scaler without conversions; after D1 — a fully hardware path. Effort: days [HYP]; risk minimal (we already write these registers from Go).
- Downside: the "video card" stays private (no standard API), and the X conversion of the UI (8-13 % of a core [CAM-derived]) remains, but it does not interfere with the video (the display's per-pixel work is hardware).

### Recommendation given the resources of "2 person-sessions, one camera"

Order: **(c) → (a) → (b)** — by increasing effort and risk, each step self-sufficient:
1. (c) — days: immediately gives "video without conversions" and a test stand for D1 (where to put frames, how to flip).
2. (a) — 1-2 sessions: removes the UI's RGBA→YYUV conversion (−40-50 % load [SDK/HYP]), formalizes access to the layers, prepares the ground for (b).
3. (b) — only if a need appears for kmssink/mpv-vo=drm/Weston (that is, after the D1 decoder works and we want standard applications without our own sink). Otherwise (b) can be skipped: our own sink (§1.2) + (a) cover all our scenarios with less work.

First steps (all read-only/local): (1) the command `write /run/lcd-mode rgba bars` on the camera — to confirm RGBA scan-out (a cheap experiment of the research series, [CODE] the command is ready); (2) check LIDT/IFMT=4 (NV12) with the same `lcd-mode`-class method — to close the open question of §1.1; (3) agree with D1 on the decoder output format and the address contract (dmabuf-fd → physical address).

---

## §5. The media set: packages, kernel, unavailable items

### 5.1 Debian bookworm armel packages (full table — PACKAGES-armel-bookworm.md (document not included))

All checked on packages.debian.org/bookworm/armel (2026-12-04): mpv 0.35.1-4 (1.05/2.9 MB), ffmpeg 5.1.9 (1.8/2.3 MB), gstreamer1.0-plugins-{base,good,bad} 1.22.0 (2.3/7.3; 2.0/7.3; 2.5/9.1 MB), gstreamer1.0-libav (0.1/0.3 MB), libdrm2 2.4.114 (0.03/0.1 MB), weston 10.0.1 (0.7/5.0 MB), libwebkit2gtk-4.1-0 2.50.6 (~20/84 MB, depends on gstreamer base+good).
The "full set" totals ~60-80 MB installed [HYP] → at 3-5.5 MB/s that is 15-30 s of reading; bake it into a squashfs, do not install in place.

### 5.2 r99 kernel options for the media set

Currently: `CONFIG_MEDIA_SUPPORT` and `CONFIG_DRM` are disabled [CODE release/kernel.config]. For a V4L2 M2M decoder (the D1 stateful variant):

```
CONFIG_MEDIA_SUPPORT=y
CONFIG_VIDEO_DEV=y
CONFIG_V4L2_MEM2MEM_DEV=y          # the core of the m2m framework (drivers/media/v4l2-core/v4l2-mem2mem.c)
CONFIG_VIDEOBUF2_CORE=y
CONFIG_VIDEOBUF2_DMA_CONTIG=y      # vb2 buffers from contiguous memory (a requirement of most M2M)
CONFIG_DMA_SHARED_BUFFER=y         # dma-buf: EXPBUF/import, the GStreamer dmabuf path
CONFIG_DMA_CMA=y  (+ CONFIG_CMA_SIZE_MBYTES=64..128)  # region of contiguous decoder/display buffers
# if D1 picks stateless (Request API) — additionally:
#   CONFIG_MEDIA_CONTROLLER=y, CONFIG_MEDIA_CONTROLLER_REQUEST_API=y,
#   controls V4L2_CID_STATELESS_H264_* (CONFIG_VIDEO_H264... in kernel 6.1 — automatic via the decoder)
CONFIG_SOUND=y / CONFIG_SND=y / CONFIG_SND_PCM=y
CONFIG_SND_SOC=y / CONFIG_SND_SIMPLE_CARD=y / CONFIG_SND_DMAENGINE_PCM=y   # §3
CONFIG_DMADEVICES=y (+ the milbeaut HDMAC/XDMAC from the mainline dump — a base for dmaengine PCM and more)
# option (b) of §4:
CONFIG_DRM=y / CONFIG_DRM_KMS_HELPER=y / CONFIG_DRM_GEM_CMA_HELPER=y (+ our mini-driver)
```

Do not enable: `CONFIG_MEDIA_CONTROLLER_DVB` (not DVB), `CONFIG_FB` (if we go the DRM/fbdev route — per (a), CONFIG_FB=y + our fbdev are needed), remove `CONFIG_NEON` (already in the r99 plan [CODE]). Approve the exact list together with D1 after the stateful/stateless choice.

### 5.3 Unavailable on armel bookworm (verified)

- **Chromium, Firefox/Firefox-ESR, Midori, Qt6-WebEngine** — no armel builds (armhf and up only) [WEB]. This finally closes the "browser" path, regardless of the CPU.
- **quickjs** — no package in bookworm ("Package not available" [WEB]); build from sources (trivial) — the only JS runtime for a fresh yt-dlp on armel.
- **deno** — no armel/armv7 builds at all; **node** — the official armv7l binaries are armhf ABI (they do not execute on our hardware) [WEB/HYP].
- **weston is present**, but useless until a DRM driver appears (same for kmssink and `--vo=drm`).
- A ready-made Milbeaut decoder driver exists nowhere (mainline/BSP) — only our own development (D1).

---

## §6. Web sources

The full list with access dates (2026-12-04) is in [LINKS.md](d4-userspace-links.md). Key items:

- Stateful V4L2 decoder API: https://docs.kernel.org/userspace-api/media/v4l/dev-decoder.html
- GStreamer v4l2h264dec (the video4linux2 plugin, gst-plugins-good): https://gstreamer.freedesktop.org/documentation/video4linux2/v4l2h264dec.html
- Stateless v4l2h264sldec (gst-plugins-bad): https://gstreamer.freedesktop.org/documentation/v4l2codecs/v4l2slh264dec.html
- mpv manual (vo=drm/x11, hwdec): https://mpv.io/manual/stable/ ; v4l2m2m-copy without EGL: https://docs.radxa.com/en/dragon/q8b/system-config/mpv
- ffmpeg 5.1 configure (v4l2_m2m autodetect, aac_fixed): https://raw.githubusercontent.com/FFmpeg/FFmpeg/n5.1.9/configure
- WebKitGTK MSE (2.18-2.20): https://eocanha.org/blog/2017/03/20/media-source-extensions-upstreaming-from-wpe-to-webkitgtk
- yt-dlp EJS (JS runtime): https://github.com/yt-dlp/yt-dlp/wiki/EJS ; release 2026.11.23: https://github.com/yt-dlp/yt-dlp/releases
- Invidious instances (~3 left): https://docs.invidious.io/instances ; Piped "dead": https://github.com/TeamPiped/Piped/issues/4257
- Pi 4 YouTube performance: https://forums.raspberrypi.com/viewtopic.php?t=380965
- Debian bookworm armel: https://packages.debian.org/bookworm/armel/ (per-package details — PACKAGES (document not included))

### What was checked and "not found" (the negative-results rule)

- A Milbeaut/Socionext Linux ASoC driver in the accessible trees: BSP 4.4.15 (no sound/), GoPro 4.19.124 (sound/soc without socionext/fujitsu/milbeaut), Ricoh GRIII 1.21.2 (no sound/), the mainline picked-list (no sound) — no ready-made pieces; usable pieces: the RTOS stack `fj\audio` (API/semantics), the mainline HDMAC/XDMAC drivers and simple-card as a framework [SDK].
- The MMIO base of the audio block in the SDK headers: no literal (addresses are produced by the runtime functions `Dd_Audio_Get_Addr_Reg_*`) — look in the EG/decompiled code [SDK].
- The NEON factor of ffmpeg h264 as a ready number — none (see L2 §7); a model with arithmetic + correlating Pi measurements was used.
