# Search for a codec driver in published sources

[Русская версия](vendor-survey.ru.md)

Date of facts: 2026-12-04 (sub-investigations D2 and D3 of the video-playback research series;
local GPL trees + the web).
Marks: [SDK] — vendor sources (path); [W] — web sources; [HYP] — hypothesis; [EST] — estimate.

## 1. The main conclusion

The December 4 review of GoPro, Ricoh, Socionext, Sony and mainline configurations and sources found no ready Linux driver for the Milbeaut SC2000/M-10V video codec in the versions surveyed.

## 2. Who is built how

| Who | OS / kernel | Who drives video | What to take |
|---|---|---|---|
| **GoPro** GP1 HERO6/7 Black, GP2 HERO8-10 (same SC2000A/M20V) | Linux 4.4/4.19 headless, `gp*` services | RTOS: capture, ISP, encoding, playback, displays, media clock gating. Linux receives finished frames/files over IPCU (the rootfs is a block device physically read by the RTOS) | Nothing ready; the IPCU bridge is not needed for us |
| **Ricoh GR III / GR IV** (same SC2000A, full GPL) | Linux 4.4.15 / 5.15.182 | RTOS; the product defconfigs have `CONFIG_FB` and `CONFIG_MEDIA_SUPPORT` commented out (GRIII_HM:197,212); the Linux fb is HDMI-only | `drivers/video/fbdev/socionext/disp8m-fb.c` (1310 lines, GPL-2.0): MAIN=YVYU, OSD=ARGB8888, pan_display+vsync — a template; the IPCU stack `drivers/sniipcu/`, `drivers/block/ipcu.c` |
| **Socionext BSP** (M-10V EVB) | Linux 4.4.15 | RTOS; Linux re-streams H.264 from the RTOS over IPCU (live555 RTSP, `m10v_multimedia_server`) | A "RTOS codec as a server" sample — not our case |
| **Sony** ZV-E10 / A7M4 (BIONZ) | Linux 3.0.27-rt / 4.9.337 arm64 | RTOS; `.config`/DTSI have no fb, V4L2 or codec; A7M4's media config exists only for the USB webcam (`USB_F_UVC=m`) | The "Linux = service OS + UVC gadget" scheme; the UDIF driver framework |
| **Nikon Z8+** (EXPEED 7) | Nikon publishes `Z8_v1.00-GPL_sources.tar.xz` (contents unverified — not downloaded) | RTOS; the WonderLantern emulators model the Wave5 codec on the host | The `nikon-wave5-decode.h` decoder state machine (GPL-2.0-or-later); the Wave5 registers do not concern us |
| **Leica M11** (SC2000-class, "Ludwig") | The image contains an RTOS (~30 MB, TOC #86) + **a Linux kernel (TOC #84)** + Stubby (TOC #80) | RTOS | Proof that a Linux kernel exists in images of this class |
| **Hasselblad X2D II** | Android + ADB | The vendor camera service | Not portable |
| Olympus (TruePic VIII) | MN103 RTOS + an ARM coprocessor running Linux (Wi-Fi + math) | image engine / RTOS | Validates the "frames never go through Linux" architecture |
| Fujifilm, Pentax K, Sigma, DJI | RTOS / a Wi-Fi Linux coprocessor | image engine / RTOS | Nothing ready |

A cross-check by markers: the Z50 image contains none of the Wave5/HEVC stack markers
(`INIT_VPU`, `vdi_allocate_dma_memory`, `HevcSem0`, `ENC_SET_PARAM`…) that are abundant in the
Z8/Z9 — the cross-check tool
[`compare_codec_markers.py`](https://github.com/n510z/z50-firmware-re/blob/main/tools/container/compare_codec_markers.py)
(canonical copy in the z50-firmware-re repository; the result table —
[`codec-marker-comparison.json`](https://github.com/n510z/z50-firmware-re/blob/main/tools/container/codec-marker-comparison.json)).
The Z50 has `H264EV1` — our 0x24070000 block.

## 3. Three conclusions

1. **The "RTOS decodes, Linux displays" scheme does not fit the Z50.** In GoPro/Ricoh the RTOS
   and Linux run simultaneously on different cores; on the Z50 Linux replaces the stock
   firmware on the same two cores — so a native driver is the only way.
2. **Addresses in foreign device trees do not match ours** (GIC 0x1d001000 vs our 0x04301000,
   SD 0x1b000000 vs 0x2A100000, DISP 0x28905000 vs 0x20144000). Use them only as a structural
   map. The relative display layout (DCORE → GR0 → GR1, a +0x1000 step) matches ours.
3. **Good pieces for a native driver**: the protocol from the SDK (`h264_decode.c`,
   `h264_ribery.c`), the mainline V4L2 driver structures (coda, rcar-vpu, hantro), VB2 +
   `vb2_dma_contig`, the `disp8m-fb.c` fbdev template, IPCU patterns — all GPL-compatible.

## 4. Corrections to earlier statements (honesty)

- A correction to the earlier CPU/performance series: "the Ricoh GR III draws its UI via disp8m-fb" was an
  exaggeration; the driver exists, but the product configs have FB/MEDIA commented out. It is
  a good template — but not "how the product does it".
- GoPro GP2: `milbeaut_m10v_defconfig` does enable media (MEDIA_SUPPORT=y, VIVID=m — a virtual
  test driver, IPCU_FS=y), but there is no hardware codec there.
- The IPCU drivers exist in the 4.4.15 trees (BSP, GR III); the GR IV 5.15 tree has no
  `sniipcu` directory.
