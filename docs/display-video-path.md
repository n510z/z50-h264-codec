# The frame path to the screen: the display video layer and zero-copy

[Русская версия](display-video-path.ru.md)

Date of facts: 2026-12-04 (sub-investigation D1: SDK `fj\disp\src\disp.c`, `__jdsdisp_lch.h`
cross-checked against our LCD replay log, see "Provenance" [STATIC]). The Go code of the video
layer lives in the [z50-linux](https://github.com/n510z/z50-linux/blob/main/README.md) repository; only what matters for the
codec is repeated here.

## 1. The zero-copy idea

The decoder has no "picture output" — it has a memory bank (VDPB) with a finished NV12M frame.
If the frame size equals the screen size, the bank address is programmed into the display video
layer (the L-layer), and the display engine scans the bank on every refresh — **no copies and no
pixels on the CPU** (SDK `BF_Disp_Set_Main_Addr`, disp.c:1408-1634). The bank swap happens on
VSYNC via LIBCTL. If the frame is larger than the screen — the L-layer hardware scaler (LRSZ,
fractional M/N, bilinear).

The camera UI lives on a separate GR layer (OSD) on top of the video, with hardware blending
(BLDCTL) and alpha (LALP).

## 2. The L-layer registers (the LCD instance, base 0x20144000) [STATIC+SDK]

| Z50 address | Name (SDK) | Purpose | Our replay now |
|---|---|---|---|
| 0x20144000 | LRST | soft channel reset | — |
| 0x20144100 | LTRG | parameter-reflect trigger | — |
| 0x20144110 | LRPGCTL | RPG timing | 1 |
| **0x20144200** | **LIDT** | input format: IFMT[4:0], NBT[9:8], IFEW, LVFM[14], CACHE[19:16] | 0x00300000 = IFMT 0 (YCC422 RP8, "YYUV"). **For video: 0x00034204 = IFMT 4 (YCC420 RP8) + NBT 512B + LVFM 1** [EST, computed from disp.c:1452-1461] |
| **0x20144204** | **LISIZE** | size IHSIZE/IVSIZE | 0x01E002D0 = 720×480 |
| **0x20144210-1C** | **LYSA[0..3]** | Y addresses of four banks | bank0 = 0xDFE00000 |
| **0x20144220-2C** | **LCSA[0..3]** | C (CbCr) addresses | 0xDFE80000 |
| 0x20144240 / 0x20144250 | LYHGA / LCHGA | Y / C strides | 0x2D0 (720) |
| **0x20144260** | **LIBCTL** | IBEN, IBSET, IBMNT — the VSYNC bank swap | 0; to swap: IBEN=1 and write IBSET |
| 0x20144400-40C | LRSZ0..3 | scaler: 1 = bilinear; HRSZM/N, VRSZM/N; crop | 1:1 = 0x00000101; 1920→720 = M/N 3/8 [EST] |
| 0x201444A0-B7 | LY2R[0..2] | the Y2R matrix | already written (BT.601) |
| 0x201444C0 / D0-F0 | LTBLASET / LCC / LGMMD | gamma/contrast | from the replay |
| **0x20144500** | **LALP** | video-underlay transparency | 0xFF |
| 0x20144600 / 04 | LDSTA / LREVDISP | position / mirroring | 0 |
| 0x20145480 | BLDCTL (DCORE) | layer blend mode | 0x2310 (already present) |

DCORE VSYNC interrupts: INTE/INTF 0x20145210/0x20145214 (the replay writes 0x0011F1F1).
HDMI — the same mechanism on the 0x20140000 instance.

The frame update order (as in the SDK `BF_Disp_Set_Main_Addr`): edit LIDT → RPGEN OFF (DSB) →
write LIDT → matrix/Lfd/size → invert the bank number → LYSA/LCSA of the chosen bank →
DSB → LIBCTL (the switch happens on VSYNC) → RPGEN ON.

## 3. What this already gives us today (without the codec)

1. A test NV12 picture into 0xDFE00000 (Y) / 0xDFE80000 (C) + LIDT → 0x00034204 — a picture
   under the UI in one day; verifies the format and layer blending. Rollback: restore LIDT,
   reboot.
2. The `write /run/lcd-mode rgba bars` command (ready in z50-linux) — verifies the RGBA
   scan-out for the UI; needed so the UI becomes a transparent layer over the video.
3. Software video through the hardware scaler even before the decoder driver: an ffmpeg NV12/YYUV
   buffer → the video plane (variant "(c)" in [roadmap.md](roadmap.md)).

## 4. Cross-references into z50-linux

- `video_plane_linux.go` — a unix socket `/run/z50-control/video`: accepts ready frames
  (720×480 YYUV) and programs the scan-out; nil restores the desktop. Today video goes through
  a CPU YYUV conversion — moving to the video layer removes that entirely.
- `video_plane_pixels.go` / `video_plane_pixels_test.go` — pixel painting/verification.
- `out/h264-stock-trace/` (a workspace folder of the z50-linux tree, see "Provenance") —
  SNAKE.NKA (a card-based collector app) and `uhd-fixture` (a 4K test clip + plane SHA-256s;
  the SHA-256 card lives in our [`fixture/`](../fixture/sha256.json)).
- `lcd_sequence.txt` — the display-init replay (already covers the L-layer addresses with a
  static picture; the banks 0xDFE00000/0xDFE80000 are reserved in the DTS).

## 5. What is missing before a "video card"

- Confirm on hardware that LIDT accepts semiplanar NV12 (two addresses in LYSA/LCSA) — one
  register read/write ([EST], see [roadmap.md](roadmap.md) steps 1-2).
- GEVG (the 2D vector GPU): its doorbell/start register was never found — there will be no
  OpenGL stack; the "video card" = display engine + a V4L2 M2M decoder + (optionally) a
  mini-DRM/KMS.

## Provenance

workspace: Z:\proshivka\линукс\out\linux-r98-responsive\src\lcd_sequence.txt (local only) (the LCD replay
log), [`Z:\proshivka\линукс\out\h264-stock-trace\`](https://github.com/n510z/z50-linux/tree/main/out/h264-stock-trace) (SNAKE.NKA, uhd-fixture). The vendor SDK files
`fj\disp\src\disp.c`, `__jdsdisp_lch.h` are quoted from the Nikon SDK sources mirror in the
workspace.
