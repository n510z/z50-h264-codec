# D2: Linux in vendor Milbeaut products — inventory of media drivers, video playback schemes, portability

[Русская версия](d2-vendor-linux-report.ru.md)

> Archival document. Original: [`Z:\proshivka\isledovania\2026-12-04-video-playback\d2-vendor-linux\REPORT-RU.md`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/isledovania/2026-12-04-video-playback/d2-vendor-linux/REPORT-RU.md), 2026-12-04.

Date: 2026-12-04. Assistant D2. Read-only of the local trees `<workspace>\mv10\sources\` + limited web.
Tags: [CAM] camera, [CODE] our code/configs, [SDK] vendor sources (path+line), [HYP] hypothesis, [WEB] web (URL).
Nothing was executed or flashed; the repositories were read as data.

---

## §0. Short answers

1. **A ready-made Linux H.264/H.265 decoder driver for Milbeaut does not exist anywhere** — not in GoPro (GP1 4.4 / GP2 4.19 / HERO10 karine), not in the Socionext BSP m10v_mono 4.4.15, not in Ricoh GR III (4.4.15) / GR IV (5.15.182), not in mainline (upstreamed only clk/dma/uart/sdhci/spi/i2c/pinctrl/reset/pwm/usb/pci/iio). [SDK] audit §1-§2; [WEB] the 2019 LKML series — basic SoC support only.
2. **The "video core" (video pipeline) in ALL products belongs to the RTOS, not to Linux.** Linux on M10V is a "service coprocessor": networking, Wi-Fi/BLE, USB/MTP, SD mount, web API. The RTOS hands frames/streams to Linux via IPCU (mailbox + shared DDR); Linux streams them (RTSP/JPEG/HTTP) or displays them through the IPCU framebuffer on the GR layer of the display. Full proof in §3.
3. **Top-3 portable pieces for our 6.1 kernel** (details and estimates in §4):
   - (a) the IPCU stack: `drivers/sniipcu/` (1250 lines) + `drivers/block/ipcu.c` (458) + `fs/ipcufs.c` — the Linux<->RTOS bridge; the key to the scheme "decode with the camera's native RTOS codec, display in our Linux";
   - (b) `drivers/video/fbdev/mlb_ipcu_fb.c` (3439 lines, GPL, Socionext/Linaro) — fbdev on the GR/DCORE of the same display block as our JDS DISP (RGBA8888/RGBA4444, pan, vsync trigger, 10 hardware area sprites, hardware expand scaling, R2Y/YCAL/CBCAL conversions in DCORE);
   - (c) `drivers/video/fbdev/socionext/disp8m-fb.c` (1310 lines) — classic fbdev: MAIN=YVYU (the video layer!), OSD0/OSD1=ARGB8888/XRGB, `pan_display`+`completion vsync` — a direct port to our scan-out (already verified earlier: the registers match our GRIDT/GRIPO/GRY2R at 0x20146xxx).
4. **The vendors' M10V peripheral addresses do NOT match the Z50 map** (GIC 0x1d001000 vs our 0x04301000 etc.) — see §2. Vendor DTS = a structural map (which blocks exist, register layout, properties), but NOT an address map. The relative display layout (DCORE → GR0 → GR1, +0x1000) matches ours at the vendors (0x20144000 → 0x20146000 → 0x20147000) [SDK+CODE].
5. **HERO7 Silver = Qualcomm APQ8053 (the Venus codec in Linux), while HERO6/HERO7 Black = SC2000A (Tavarua/Chopes) — the same die as the Z50 class.** The only "video in Linux" found on the M10V class is NOT a hardware decoder but: RTSP re-streaming of an H264 stream from the RTOS (killsmm), IPCU-fb output of frames from the RTOS (BSP/GR III HDMI), and Qualcomm-Venus on a different SoC (HERO7 Silver, for contrast).
6. Sound: the Linux part of M10V products has no audio drivers at all (AUM0..AUM5 are RTOS clocks). The GR4-DOOM mod explicitly documents "No sound".

---

## §1. Inventory of media drivers across the trees

### 1.1 `hypoxic_GP2-linux-4.19.124` (GoPro GP2 / HERO8-10, kernel 4.19.124)

Full list of Milbeaut files: `git ls-files | grep milbeaut` → 60+ files. Media/display/sound: **absent** (drivers/media = stock 4.19, no socionext; drivers/video/fbdev = stock; sound/soc without socionext).

| Driver | Block | config | Note |
|---|---|---|---|
| drivers/clk/clk-milbeaut.c | CCU 0x1d021000 | M10V_CCU | mainline |
| drivers/clocksource/timer-milbeaut.c | 0x1e000050, IRQ91 | | mainline |
| drivers/dma/milbeaut_hdmac.c | 0x1e100000/110000, IRQ124-139 | | mainline |
| drivers/dma/milbeaut-xdmac.c | 0x1c250000, IRQ17-20 | | mainline |
| drivers/mmc/host/sdhci-milbeaut.c | 0x1b000000/010000/020000, IRQ273/265/268+271 | | mainline |
| drivers/tty/serial/milbeaut_usio.c | 0x1e700000..070, IRQ140-155 | | mainline |
| drivers/i2c/busses/i2c-milbeaut.c | 0x1e003000/3400/3800, IRQ101-103 | | already present in 4.19 |
| drivers/spi/spi-milbeaut.c | 0x1e800000+, IRQ156-158 | | |
| drivers/pwm/pwm-milbeaut.c | 0x1e001000..1c00+0x1e12..15, IRQ110-117 | | |
| drivers/reset/reset-milbeaut.c | 0x1b110000 | | |
| drivers/pinctrl/pinctrl-milbeaut.c | 0x1d022000 | | |
| drivers/usb/dwc3/dwc3-milbeaut.c | 0x19c00000, IRQ264 | | |
| drivers/pci/controller/dwc/pcie-milbeaut.c | 0x19150000, IRQ243/245 | | |
| drivers/iio/counter/milbeaut-timer64.c, milbeaut-updown* | 0x1e000100 | | |
| drivers/platform/milbeaut/{cclogic,milbeaut_exsint,milbeaut_misctop} | 0x1b110f00 etc. | | exsint IRQ281 |
| drivers/bus/milbeaut_noc.c | NoC | uapi | |
| **drivers/sniipcu/** (sni_ipcu_drv.c 449, sni_ipcu_comm.c 179, sni_ipcu_parts.c 618, shared_mem/) | IPCU mailbox 0x1c251000/0x1c252000 | CONFIG_SNI_IPCU | GPL v2, IPCU Linux<->RTOS |
| **drivers/block/ipcu.c** (458) | IPCU vblk | CONFIG_IPCU_VBLK | a block device on top of IPCU |
| **fs/ipcufs.c** | IPCU FS | CONFIG_IPCU_FS | "remote filesystem proxy" — the files are served by the RTOS |
| drivers/snidsp/ (sni_dsp_ipcu_*) | DSP on top of IPCU | | CV-DSP (not audio) |

DTS: `arch/arm/boot/dts/milbeaut-m10v.dtsi` (compatible "socionext,sc2000a" — line 11; IPCU nodes lines 238-246), evb/evb-vbd/bsp_evb; arm64: `milbeaut-karine.dtsi`/m20v (Cortex-A53, GIC-v3) — HERO10; the node map is in `EXTRACT-m10v-dts-map.md`.
defconfig: `arch/arm/configs/milbeaut_m10v_defconfig` lines 194-209 (MEDIA = UVC+vivid), 347 IPCU_FS, 374 SNI_IPCU; **FB=y without a driver, no SOUND** (full breakdown in `EXTRACT-defconfigs-media.md`).
Bindings: `Documentation/devicetree/bindings/sniipcu/socionext,ipcu-device.txt` — the mailbox protocol (dst-unit/dst-mb/src-int-ch/dst-int-ch/direction=send|recv).

### 1.2 `hypoxic_gopro-HERO7` (dumps, not a kernel; 39 files)

- `silver/45_dtbdump_GoPro._APQ8053_Tasmania.dts` — **HERO7 Silver = Qualcomm APQ8053**: the Venus codec in Linux (`qcom,venus@1de0000`, lines 8903+, HFI, venus_fw/venus_sec_bitstream CMA pools, lines 3050-3204), the MDSS display (`qcom,gcc-mdss-8953`, line 6513). This is the only case of "hardware video under Linux" in the sample, but on a NON-Milbeaut SoC.
- HERO6 "Tavarua" and HERO7 Black "Chopes" = **Socionext SC2000A EVB w/ RTOS VBD** (`h6vsh7compare`: "Socionext SC2000A EVB", ttyUSI0/1 MMIO 0x1e700010/0x1e700000, devmem 0x28828240).
- `dmesg`: Linux 4.4.15 SMP PREEMPT, `root=/dev/nandblk` (the root comes from the RTOS via IPCU), `console=ttyUSI0`; kernel threads `[ipcufs_recv]`, `[vblk_recv]` (`ps` lines 21, 69).
- `ps`: GoPro userspace — `gpChpIpc, gpChpTestChannel, gpUsb, gpCamApi, gpNet, babyblue, gpBtMan, gpAth, gpUdp, gpPlatform, gpHttpServer, gpControlD, gpBleSdkD, gpTunnelD, womDaemon` + busybox/finit. No media players.
- `rtos_tasks`: the pipeline RTOS threads — `H265SRCN` (H265 source/encode!), `CAP_CTRL, SYNCCTRL, SEN_INT/VD/HD/IF0-3, LTM_*, CNR_OTF, PAS_*, B2B*, SRO1/2, STAT_INT` (the ISP pipeline) — the whole video pipeline is in the RTOS.
- `rtos_boot`: lines 1056-1066 `init_playback, init_disp_lcd, init_disp_hdmi, init_disp_ext_av/ext_lcd`; lines 1171-1198 `Open Module[8..11] AV_MOD_HANDLE_DISPLAY_LCD/HDMI/EXT_LCD/CVBS` — playback and all displays are opened by the RTOS.

### 1.3 `m10v_mono` (Socionext BSP: linux-4.4.15 + ca7_rtos + app)

Kernel: the drivers directory — `block clk clocksource dma i2c input mailbox mmc net pci pinctrl reset sniipcu spi tty uio usb video`. **drivers/media is absent** — there are no V4L2 codec/JPEG drivers.

| File | Lines | What it is |
|---|---|---|
| drivers/video/fbdev/mlb_ipcu_fb.c | 3439 | **fbdev for SC2000A** (compatible "socionext,sni-gr"): DCORE display registers (DISP_DCORE_TRIG 0x200, VCYC 0x308, OHSIZE 0x32C, R2Y 0x490, YCAL 0x4B0, CBCAL 0x4BC, CLIP...), frames arrive from the RTOS via IPCU (mailbox + the physical address `input_image_ph_address`), IFMT_RGBA8888=0 / IFMT_RGBA4444=2 (lines 104-105), FBIOSWITCH_GR_SETTING, 10 areas |
| drivers/video/fbdev/socionext/disp8m-fb.c | 1310 | a legacy driver for **M8M/MB86S7x** (Kconfig: "used in Socionext mb86s27"), the Linaro fdb framework; 3 fbs: OSD0/OSD1 = DRM_FORMAT_ARGB8888/XRGB8888, MAIN = DRM_FORMAT_YVYU (lines 78-91); vsync/flip completion |
| drivers/video/fbdev/socionext/f_hdmi_tx14.c | 1367 | HDMI TX 1.4 (MB86S70) |
| drivers/video/fbdev/socionext/disp8m-dpi.c | 223 | a DPI panel |
| drivers/video/fbdev/socionext/fdb.c | 479 | the fdb "framebuffer display bridge" helper |
| drivers/sniipcu/* + drivers/block/ipcu.c | ~1700 | IPCU (as in GP2) |

DTS `arch/arm/boot/dts/sc2000.dtsi` (compatible "milbeaut,sc2000a"): fb_gr00/gr01 (LCD dcore 0x28905000, lines 1006-1097), fb_gr10/gr11 (HDMI dcore 0x28901000, lines 1091-1121); xdmac 0x1c250000 IRQ17-20 (lines 671-680); IPCU 0x1c251000/0x1c252000 + shmem 0x4fe90000 (lines 716-723). The full map is in `EXTRACT-m10v-dts-map.md`.

Applications (`app/`):
- `m10v_HDMI_UI` — Qt/Embedded (QWSServer, `main.cpp:17` transparent background), **a static UI from PNG resources** (camera/video icons, SD status, GPS, resolution captions), messages arrive over ZeroMQ (`-lzmq -lsodium`, file `qte-fthdmi.pro`); **it does not draw video**.
- `m10v_multimedia_server` (= the public `killsmm_m10v_multimedia_server`, see §3.4) — receives VIDEO/AUDIO/RAW/YUV/JPG/META streams from the RTOS over IPCU555, a live555 RTSP server, JPEG/YUV capture, MediaRecorder, a GPS SEI encoder.
- `vue-app` — a web panel (Vue) for the server.

### 1.4 `linux-mainline-milbeaut` and `linux-mainline-analogs-8d7fe988`

- The first is a set of 10 files that went into mainline: `clk-milbeaut.c, milbeaut-hdmac.c, milbeaut-xdmac.c, milbeaut_usio.c, sdhci-milbeaut.c, timer-milbeaut.c, platsmp.c, milbeaut-m10v.dtsi, milbeaut-m10v-evb.dts, uniphier-sd.c`. **Media/display were not upstreamed.** [SDK]
- The second is our reference collection (SOURCES.md): exynos_drm_fimd (display windows), dw-mipi-dsi (the same IP as 0x2014C000 of the Z50), clk/reset/pwm analogs. [CODE]

### 1.5 `ricoh-imaging_oss` — GR III (GRIII_221/linux-kernel-1.21.2 = 4.4.15) and GR IV (GRIV_121/linux-5.15.182)

GR III: the same BSP basis as m10v_mono (sc2000.dtsi), plus the boards `mlb01-ricoh-GRIII_BB/HM/PP_uartoff/evb/hdk/r03010.dts`. The fbdev files are the same (mlb_ipcu_fb.c 3508 lines + socionext/disp8m-*). Important:
- In Ricoh's `sc2000.dtsi`, **fb_gr00/fb_gr01 (LCD GR) = status "disabled"** (lines 1006-1090); in `mlb01-evb-rtos.dtsi` only `fb_gr10` is enabled (HDMI GR0, 0x28902000) with the fhd-vga/fhd/4k patterns and `draw_addrss = <0xA962C000>` (a fixed physical address of a frame from the RTOS), `fb_common` IPCU unit1 ch5/4 (lines 493-640).
- In the production defconfig `milbeaut_ricoh_GRIII_HM_defconfig` the line **`# CONFIG_FB=y` is commented out** — the GR III Linux has no fbdev at all.
- The GIC black-list in the boards (`GRIII_BB.dts:14`): Linux owns only SPI 141/143/149/151 (usio-BLE/terminal), 261-265 (IPCU etc.), 273/274 (WiFi SDIO) — everything else (including the entire video pipeline) is given to the RTOS.
- GR III daemons (from `gr3x-fw-hack/docs/system.md` [SDK]): camctld, sysmgrd, netmgrd, bled, webapid (CrowCpp), usbd, mtpd; the libraries libshmem_manager.so, libcmfwk.so (IPCU), libcamera-controller.so. Yocto Poky 2.2.

GR IV (5.15.182): even more ascetic — drivers: `block clk dma i2c mmc net pinctrl reset snihotplug spi tty usb` (no video / no fbdev); a 302-line defconfig, `# CONFIG_FB=y` and `# CONFIG_MEDIA_SUPPORT=y` commented out; SNI_IPCU/IPCС_FS=y. DTS `sc2000-ricoh.dtsi` — a full map without display/codec (see the extract). The GR IV Linux memory = 160 MB out of 2 GB (0x40000000-0x43000000 + 0x44f00000-0x4bf00000), the RTOS at 0x53000000 [SDK radium-wang docs/firmware-and-shutdown-image-research.md:40-46].
Comparison 4.4.15 → 5.15.182: the kernel upgrade did NOT bring media drivers; GR IV cut the kernel down even harder (fbdev removed entirely). Conclusion: even a new vendor Linux 5.15 on M10V has no video pipeline.

### 1.6 `killsmm_m10v_multimedia_server` and `killsmm_m10v_qt_host_controller`

- multimedia_server (= `m10v_mono/app/m10v_multimedia_server`, the README is in Chinese; translation: "a service running on the M10V that accepts the video streams and images returned by the RTOS"): `src/live555_server.cpp` — RTSP (live555), `src/ipcu555_subsession.cpp:11` — `H264VideoStreamDiscreteFramer` → `H264VideoRTPSink` (the H264 elementary stream comes FROM the RTOS; Linux only packs it into RTP); `src/ipcu_stream.c` — RTOS commands (`start_preview/start_record/capture_pic/set_resolution/set_jpeg_quality`, the enum `E_FJ_MOVIE_VIDEO_SIZE_*` 320x240..5472x3648); `include/stream_receiver.h` — the stream types VIDEO=0x100/AUDIO=0x200/RAW=0x300/YUV=0x400/JPG=0x500/META=0x10000; GPS SEI injection into H264 (`sei_encoder`).
- qt_host_controller — a desktop Qt client: an HTTP API to the camera (httpcameracontroller.cpp: camera_if_direct/sync_time/ae_mode/iso/shutter/digital_zoom...), QMediaPlayer in mainwindow, filedownloader. The codec runs on the host — not on the camera.

### 1.7 Other candidates — the check "is this Milbeaut?"

| Repository | SoC/platform | Verdict |
|---|---|---|
| `soralis0912_MB8AC031-CFW` | Fujitsu MB8AC031/MB8AC018 (the PIX-DT295/GV-M2TV tuners), FR30+ARM, its own FW without Linux | a Milbeaut family member, but a TV tuner, not our class |
| `ea_bosch_headunit_root` | Nissan/Bosch lcn2kai: ARM11 MPCore 400MHz, RbcmRTOS + a Linux guest, a service registry, message-queue IPC RTOS<->Linux | NOT Milbeaut; useful as an ASMP RTOS+Linux pattern (rtos_interaction.md) |
| `keowu_--_sjcam` | SJCAM SJ4000 Air = Allwinner V3, Android 4.4 + MiniGUI + Binder (sdv) | NOT Milbeaut |
| `aiaadikari-glitch_coolpix-p600-re` | Coolpix P600 = Zoran COACH, MIPS32 LE, ThreadX+Linux | NOT Milbeaut |
| `huwanduf_P7000-SCN-Firmware` | Coolpix P7000, a mod of SCN scenes (SCN = scene, not a SoC) | NOT Milbeaut |
| `overscanindustries_koma` | Ricoh GR DIGITAL 2005 (not M10V), tethered live view/webcam | NOT our class |
| `19h_ida-uniphier-ipp` | Panasonic UniPhier IPP (e_machine 0x1040) disassembler | NOT Milbeaut (UniPhier) |
| `zhaoo_m10v` | "M10V — a workbench for Ricoh GR firmware customization": a generator of mod firmwares for GR III/IIIx/GR IV/GR II | the GR family = M10V; RTOS patches, Linux untouched |
| `23202_goprofw` | GoPro (an 8K60 model, a 257 MB GPRO container): "8K60 is limited not by Linux and not by configs, but by the encrypted RTOS image p2"; the Linux side is identical between FW versions; a Yocto rootfs, usr/local/gopro/etc/<model>/settings.json | GoPro = Milbeaut [SDK README] |
| `GoPro-Research` | dumps of HERO6-11: HERO10 = "Socionext KARINE EVB" 4.19.124 [SDK dmesg.txt]; the RTOS clock-select commands: EMMC/SDIO/DIPIXELCLK0/1/FAPCLK/GPU2D/JPEG/NETR/HEVCC0/HEVCB0/HEVCB1/HEVCBP/NPSEL/NPCLK/AP0-3/APCLK0-3/NETAU/AUM0-5 — all media clocks are under the RTOS [SDK "rtos socionext FJ commands...txt"]; ps of HERO10: the same gp* daemons, gpHttpServer 320 MB VSZ | the main M20V reference |
| `cqkking_ricoh-gr4-4k-mod` | a GR IV firmware mod: 3K (3072x1728) H264 48 Mbit/s — RTOS patches: SelectSensorDriveMode 0x5365693c, LiveViewMovieSetup 0x5365A718, MovieRecordTable slots, aligned Y/UV buffers (5.31M Y + 2.65M UV), "Hardware VPU Macroblock Grid 192x108 MB (0x5100)", SPS Level 5.1 | proves: a SC2000A-class VPU encodes 3K/48 Mbit; control is via the RTOS functions 0x53xxxxxx |
| `Nielk74_ricoh-gr3-doom` | DOOM on GR III fw 2.10: the patch fwdc239b.bin; `tools/gr3_doom.c:179 gr3_blit()` — writing u32 pixels into the RTOS live-view canvas (a descriptor, address 0x40000000..0xC0000000); "draws only on the live-view canvas" | GR mods = RTOS surfaces, NOT Linux /dev/fb0 |
| `lemonadesaltbagel_GR4-DOOM` | README: "No sound. The game is silent." | sound is not that easily available in RTOS mods |
| `radium-wang_ricoh-gr4-*` | GR IV: FDT compatible milbeaut,sc2000a, Linux 160 MB, the bridge `lcmd`→`ExecLinuxCommand`→sysmgrd (popen) — the RTOS sends commands into the Linux shell; getty ttyUSI0, rc.local ttyUSI1 | an RTOS→Linux command bridge |
| `gr3x-fw-hack` | GR III: an analysis of camctld/sysmgrd/webapid, cwe_checker, EMBA | the GR III Linux userspace — service-oriented |
| `aa2246740_projectricoh`, `nils-fl_RicohGR`, `ahonn_GRKit`, `idontknownihil_gr3-film-mods`, `caioluders_gr3x-lain-edition`, `cqkking_ricoh-gr4-{ai-af,hlg}` | GR mods of the same family (RTOS patches / SD mods) | no Linux media |
| `ADCDS_gopro-root`, `KonradIT_gopro-firmware-archive`, `gopro_OpenGoPro` | root packages / a firmware archive / the OpenGoPro HTTP-WS API | no new media facts (see the previous reports) |

---

## §2. Map of M10V peripherals from the vendor DTS and the cross-check against the Z50

The full node table is in `EXTRACT-m10v-dts-map.md` (next to the report). The key points:

1. All vendor DTS: `compatible = "milbeaut,sc2000a"/"socionext,sc2000a"` — GoPro HERO6/7 Black, the BSP, GR III, GR IV. This confirms that the Z50 class (EXPEED 6 = SC2000A) is the same die family.
2. **The absolute bases do NOT match our Z50 map**: GIC 0x1d001000 (ours 0x04301000), UART 0x1e700010 (ours 0x2C090020), SD 0x1b000000-0x1b020000 (ours 0x2A100000/0x2A200000), USB 0x19c00000 (ours 0x2AA00000), DISP DCORE 0x28905000/0x28901000 (ours 0x20144000/0x20140000). => Use the vendor DTS as a **structural** map (which blocks, layout, driver properties), not as an address map. Possible reasons: a different interconnect revision / an M10V SKU [HYP].
3. **The relative display layout matches**: at the vendors DCORE(LCD)=0x28905000, GR0=0x28906000, GR1=0x28907000 (a +0x1000 step between the GRs, DCORE separate); ours OSD0=0x20146000, OSD1=0x20147000 (a +0x1000 step) — the same GR-channel topology; the internal DCORE/GR register offsets from mlb_ipcu_fb.c (TRIG 0x200, OHSIZE 0x32C, IPO 0x03020100) correspond to our already verified 0x20146200/0x20146210 [SDK+prev report PERF §6].
4. In the Linux DTS of all vendors **there is not a single video-pipeline node**: the codec (H264/HEVC), JPEG/JEM, ISP/sensor, GPU2D, I2S/AUM, JIT — all absent. On M20V (HERO10) they are visible only as the RTOS clock-select commands (HEVCC0/B0/B1/BP, JPEG, GPU2D, DIPIXELCLK0/1, AUM0-5) [SDK GoPro-Research].
5. Nodes we do not have in Linux and that could be added following the vendor pattern: I2C x3 (IRQ101-103), SPI x3 (156-158), PWM x4 (110-117), hdmac/xdmac (already in mainline 6.1), timer64/IIO, exsint, misctop, NoC, IPCU (0x1c251000 — our addresses are unknown [HYP]), usio-uart (we already use a UART), sdhci ch2 UHS-II, ogma-ethernet, PCIe.
6. IPCU: the mailbox registers 0x1c251000/0x1c252000 + shmem 0x4fe90000 (sync 0x32 bytes) + buffers in DDR (GET_IPCU_BUFFER_ADDR_2GB); on the GP2 evb the Linux<->RTOS channels = SPI 22/25/26/28/31/32/35/37/38/40/43/45/47/48; on the GR III Linux owns SPI 261-265. The protocol — `Documentation/devicetree/bindings/sniipcu/socionext,ipcu-device.txt` [SDK GP2].

---

## §3. How video playback under Linux is arranged in these products

### 3.1 GoPro (GP1 HERO6/7 Black = SC2000A; GP2 HERO8-10 = karine/M20V)
- **Linux is a headless service**: finit+busybox, the gp* daemons (gpCamApi — RPC to the RTOS, gpChpIpc — "Chopes IPC", gpHttpServer — serving files/previews over HTTP, gpControlD — control, gpAth/gpNet/gpUdp — networking, gpBleSdkD/womDaemon — BLE/wake-on-mobile). rootfs = ext4 on `/dev/nandblk` — a block device that the RTOS physically reads and forwards to Linux over IPCU (the kernel threads `vblk_recv`, `ipcufs_recv`) [SDK HERO7 ps/dmesg].
- **The entire media pipeline is in the RTOS**: capture (SEN_*), ISP (LTM/CNR/PAS/SRO), H265/H264 encode (H265SRCN), playback (`init_playback`, AV_MOD_HANDLE_DISPLAY_LCD/HDMI/CVBS), all displays (the internal LCD over SPI st7796s, the front panel st7570, HDMI) [SDK rtos_tasks/rtos_boot].
- Linux never touches the video codec: the 4.19 and karine configs contain not a single codec/fb/media driver; HERO10: gpHttpServer holds 320 MB VSZ (it caches previews/photos and serves them over HTTP), but the frames are supplied to it by the RTOS.
- The clock management of the media blocks is also the RTOS (FJ_Top_Set_Clock_Select_HEVCC0/HEVCB0/HEVCB1/HEVCBP/JPEG/GPU2D/DIPIXELCLK/AUM0-5) [SDK].

### 3.2 Socionext BSP (m10v_mono EVB)
- The path of displaying a frame by Linux: the RTOS places the frame in DDR and writes the IPCU mailbox → `mlb_ipcu_fb.c` reads the message, programs the GR channel (the GRSA address, size, IPO 0x03020100, TRIG) → display. The Linux-fb formats: RGBA8888/RGBA4444. For video, the MAIN YVYU layer stays with the RTOS (the disp8m path on the EVB).
- `m10v_HDMI_UI` — a static Qt/QWS picture on top of the fb; `m10v_multimedia_server` — an RTSP server of H264+JPEG+YUV from the RTOS.
- I.e. even in the "reference" Socionext BSP, video decoding in Linux is absent — there is only the reception of READY-MADE frames/streams.

### 3.3 Ricoh GR III / GR IV
- GR III: Linux 4.4.15 (Yocto Poky 2.2) — the camctld/sysmgrd/netmgrd/bled/webapid/usbd/mtpd services; **no fbdev** (commented out in the defconfig), the LCD is drawn by the RTOS; the Linux fb (IPCU) is enabled only for HDMI GR0 (fb_gr10) with a fixed buffer at 0xA962C000 [SDK dts].
- GR IV: Linux 5.15.182 — 160 MB, even fewer drivers, fbdev removed; the RTOS→Linux bridge `lcmd` (ExecLinuxCommand → sysmgrd → popen) [SDK radium-wang].
- All "video" functions (including the new 3K mod by cqkking) are patches of the RTOS image: LiveViewMovieSetup, MovieRecordTable, the VPU MB-grid 192x108, the CIS modes of the sensor.
- The DOOM mods draw into the RTOS live-view canvas (a 32bpp blit through the surface descriptor); sound: "No sound" [SDK Nielk74 README, lemonadesaltbagel README].
- Conclusion: "how the GR III plays video" — not through Linux at all: decode+output = RTOS; the Linux part takes no part.

### 3.4 killsmm (a public project on top of the BSP)
Architecture: RTOS (codec+ISP) → IPCU555 (mailbox + frames in DDR) → a Linux server → live555 RTSP (H264 discrete framer + GPS SEI) + HTTP JPEG/YUV capture + MediaRecorder (writing files) + a vue panel. RTOS control — the cmd_set/cmd/param commands (start_preview=0x0,0xb,0x2; start_record=...,0x8; set_resolution=0x1,<channel>,<enum FJ>). This is a READY-MADE example of "the native RTOS codec as a backend for Linux applications" [SDK].

### 3.5 HERO7 Silver (Qualcomm, for contrast)
The only found case of a "video core under Linux" in action cameras — APQ8053: a Venus V4L2 codec (venus@1de0000 + the venus firmware + the secured CMA pools bitstream/pixel/non_pixel), an MDSS display, the Android stack. Useful as a model of organization, but not portable to M10V (different hardware) [SDK silver dtbdump].

---

## §4. What is ready for porting to our 6.1 kernel (ranked)

| # | Piece | Source | Size/estimate | What to do for 6.1 |
|---|---|---|---|---|
| 1 | **the IPCU stack**: sni_ipcu_drv (449) + sni_ipcu_comm (179) + sni_ipcu_parts (618) + shared_mem + block/ipcu.c (458) + fs/ipcufs.c | [SDK] m10v_mono\linux-bsp\linux-4.4.15\drivers\sniipcu\, drivers\block\, fs\; also in GP2 4.19 and Ricoh 4.4 | ~1.7-2.5 thousand lines; 2-4 days | 4.4→6.1: the platform driver API is mostly compatible; replace on-of-address, check the mailbox API (not required — an own protocol); our IPCU address is unknown [HYP] — find it from the EG firmware; parameterize the channels via DTS |
| 2 | **mlb_ipcu_fb.c** (3439) — the GR/DCORE fbdev with IPCU frames | [SDK] m10v_mono\...\drivers\video\fbdev\mlb_ipcu_fb.c; Ricoh GRIII_221 (3508) | 2-4 days | the fbdev API is alive in 6.1 (fb_ops/fb_var_screeninfo/pan_display); remove the uapi/ipcu_userland dependency if the IPCU is our own; substitute our bases (0x20144000 DCORE, 0x20146000/7000 GR); cross-check IFMT against ours (ours OSD0 YYUV IFMT=6 [CODE] — the vendor codes 0=RGBA8, 2=RGBA4444; the table of M-10V IFMT codes is yet to be collected) |
| 3 | **disp8m-fb.c** (1310) — MAIN=YVYU + OSD0/1=ARGB, pan_display+vsync-completion | [SDK] m10v_mono\...\fbdev\socionext\disp8m-fb.c; Ricoh the same | 1-2 days (cut out the ~150-line fdb dependency) | already studied in detail earlier (PERF §6); for 6.1: the register/framebuffer-alloc APIs are stable; our scan-out OSD0 will accept the RGBA variant of this driver; timers→timer_of, the vsync completion = a completion on the display IRQ (which IRQ the JDS DISP has — to be determined [HYP]) |
| 4 | **xdmac/hdmac** — already in mainline (6.1 has milbeaut-xdmac/hdmac in drivers/dma) | mainline | 0 (present) | only a DTS node with our addresses; the CONFIG in our 6.1 just needs checking [CODE] |
| 5 | i2c-milbeaut / spi-milbeaut / pwm-milbeaut / reset-milbeaut / pinctrl-milbeaut / timer64 / exsint | [SDK] GP2 4.19 (already 4.19-style) | 0.5-1 day each | minor API fixes; needed only if peripherals on these buses appear |
| 6 | sdhci-milbeaut / milbeaut_usio | mainline | 0-0.5 days | most likely already in our 6.1 (our SD works) [CODE] |
| 7 | **the H.264 decoder driver** | DOES NOT EXIST | — | see §5. The only path to "hardware YouTube" — option A: IPCU + the camera's RTOS codec (see item 1 + the study of the EG-RTOS commands, which assistant D1 is doing using the SDK h264_decode.c); option B: writing a V4L2 M2M driver for 0x24070000 from scratch (the Ribery firmware from the SDK is required, outside this part) |
| 8 | Audio (I2S/AUM) | DOES NOT EXIST in the vendors' Linux | — | not even a sample; RTOS only |

The practical combination for the "YouTube on the camera" goal: our VLC/WebKit (armel, soft-float) remains a software decoder; the alternative without writing a codec driver — items 1+2: make the camera's stock RTOS decode the file (commands of the killsmm rtos_cmd kind: movie_open/play from the SDK fj\movie) and receive the frames in Linux via IPCU for display through mlb_ipcu_fb/disp8m. For this, the EG-RTOS protocol is needed (the low level is the D1/SDK zone), but the transport and the display already have ready GPL samples.

---

## §5. What was NOT found (honestly)

1. A Linux H.264/H.265 decoder (and encoder) driver for Milbeaut M10V — no ready-made one anywhere; zero in mainline and in the vendor trees. Usable pieces for writing one ourselves: the V4L2 M2M structure — the stock examples (vim2m, mtk-vcodec, s5p-mfc in the GP2 4.19 tree as templates), the IPCU protocol, the DCORE registers. The 0x24070000 block itself does not appear in the vendor Linux DTS.
2. A V4L2 JPEG (JEM) driver for M10V — none (the JPEG clock only in the M20V RTOS commands).
3. ASoC/I2S drivers for M10V — none in any tree; sound is absent in the GR mods.
4. A Milbeaut fbdev/DRM driver in mainline — none (disp8m/fdb were never upstreamed; [WEB] confirmed by a search).
5. "YouTube/a browser under Linux on a Milbeaut camera" — no examples found; the GoPro gpHttpServer serves media over HTTP but does not consume it.
6. The IPCU address on the Z50 (EG) die — not determined in this part (it was not searched for in the EG dumps; [HYP] that it exists — very high: IPCU is present in the BSP, GoPro and Ricoh on SC2000A).
7. The `tkernel`, `tron-forum_*`, `m10v_ca7_rtos` trees (the RTOS side) — deliberately not duplicated: this is assistant D1's zone.

## Files
- `<workspace>\isledovania\2026-12-04-video-playback\d2-vendor-linux\REPORT-RU.md` — this report
- `<workspace>\isledovania\2026-12-04-video-playback\d2-vendor-linux\EXTRACT-m10v-dts-map.md` — the full map of M10V peripherals from the DTS + the cross-check against the Z50
- `<workspace>\isledovania\2026-12-04-video-playback\d2-vendor-linux\EXTRACT-defconfigs-media.md` — the defconfig media options of all vendors

## Web sources [WEB]
- https://lkml.rescloud.iu.edu/hypermail/linux/kernel/1903.0/01378.html — [PATCH v4 00/10] Add basic support for Socionext Milbeaut M10V (basic SoC only)
- https://lwn.net/Articles/629162 — Support for Fujitsu MB86S7X SoCs (LWN, the ancestor of the BSP)
- https://gethypoxic.com/blogs/technical/socionext-gp1-sc2000a-study — Socionext GP1/SC2000a/M10v study (the boot layout: M0 + stubby + DTB + linux)
- https://www.microcontrollertips.com/image-processing-ic-targets-drones-action-cameras — SC2000 = the 8th-generation Milbeaut M10V
- https://socionextus.com/wp-content/uploads/2017/07/SC2000__SNA-Info_high-res-.pdf — SC2000 product info
- https://android.googlesource.com/kernel/common/+/refs/tags/android13-5.15-2024-11_r10/drivers/gpio/gpio-mb86s7x.c — mb86s7x gpio in mainline

## Provenance

- `<workspace>` — the research workspace [`Z:\proshivka`](https://github.com/n510z/z50-open-gate/blob/main/collection/README.md) (not included in the repository).
