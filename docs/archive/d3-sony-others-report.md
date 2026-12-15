# D3: Sony, newer Nikon (EXPEED 7), Hasselblad/Leica/Pentax/Sigma/Fujifilm/Olympus and others — how their Linux and video are arranged

[Русская версия](d3-sony-others-report.ru.md)

> Archival document. Original: [`Z:\proshivka\isledovania\2026-12-04-video-playback\d3-sony-others\REPORT-RU.md`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/isledovania/2026-12-04-video-playback/d3-sony-others/REPORT-RU.md), 2026-12-04.

Date: 2026-12-04. The owner's question: how Linux worked with video (the hardware video pipeline) at Sony, GoPro and other devices, and what can be taken for our Linux 6.1 on the Z50 (Milbeaut M-10V, 2xA7 without NEON).
Markers: **[CAM]** read in local code, **[CODE]** our code/configs, **[SDK]** vendor sources, **[QEMU]** emulator, **[WEB]** web (all URLs opened 2026-12-04), **[HYP]** hypothesis.
Nothing was executed or downloaded; only reading of the local trees and the web.

Context of the previous reports: [`..\..\2026-12-04-Z50-H264-PLAYBACK-RU.md`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/isledovania/2026-12-04-Z50-H264-PLAYBACK-RU.md) (the H.264 driver of the Z50 in EG),
[`..\..\2026-12-04-EMULATOR-SOURCES-ITOGI-RU.md`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/isledovania/2026-12-04-EMULATOR-SOURCES-ITOGI-RU.md) (the abaeyens encoder model, WonderLantern EXPEED 7).

---

## 0. Short answers

1. **One picture everywhere: Linux in the camera does NOT own video.** At Sony (BIONZ X/XR), Ricoh GR III/IV
   (Milbeaut SC2000/M-10V), Hasselblad X2D II (Android), Samsung NX (Tizen), Olympus (a Linux coprocessor),
   Leica M11 (RTOS + a Linux kernel in the image) — the video pipeline (sensor→ISP→codec→display) lives in the RTOS/proprietary
   service, while Linux serves networking, USB, storage and the interface. Not a single GPL dump contains either a codec
   driver or a display driver for the video pipeline. Ready-made "hardware decoder → display" code under Linux
   **exists nowhere**; the usable pieces are listed in §5.
2. **The most valuable thing for us is Ricoh GR III/IV (Pentax): there we have the same SC2000/M-10V SoC family as the Z50,
   and Ricoh published the complete GPL sources** of Linux 4.4.15 (GR III) and Linux 5.15.182 (GR IV) with
   the platform `mach-milbeaut`, the DTS `sc2000*.dtsi`, the IPCU drivers (RTOS↔Linux), an IPCU block
   device and the fbdev `socionext/disp8m` — these are direct GPL-2.0 templates for our tree [CAM].
3. **Nikon itself publishes the GPL for the Z8** (`Z8_v1.00-GPL_sources.tar.xz`, [WEB]) — the contents are unverified
   (downloading is forbidden); if there is a kernel there, it is the first public Linux source of EXPEED 7. Separately, in
   the Leica M11 (the same SC2000 SoC class, "Ludwig") the firmware contains both the RTOS and the **Linux kernel (TOC #84)**,
   and the Stubby bootloader (TOC #80) — i.e. for some cameras of the EXPEED class, Linux is present in the image even
   under RTOS control [CAM].
4. **WonderLantern z8/z9-qemu (GPL-2.0-or-later) — a ready reference of the Wave5 protocol** (EXPEED 7):
   registers, the FIO handshake, the CREATE command with work/ring buffers, a command queue of depth 4,
   two banks of 32 frame buffers each, completion via an IRQ and a counter — portable as a sample
   of the "decoder → frames → display" state machine and as the "codec on the host in QEMU" pattern [QEMU].
5. **Hasselblad X2D II = Android** (the device `eagle2_hb722`, ADB, SELinux): the camera UI is QML/Qt,
   the MOD functions are C daemons with a SHA-256 manifest under `/system/camera-mods/`, playback zoom —
   a local HTTP server serves frame regions to a QML client. Instructive architecturally; the code
   is Android-dependent — not portable [CAM].
6. **What is not portable**: the Hasselblad Android/Qt stack; the RTOS models of Panasonic/Fujifilm/Olympus/Pentax-K
   (no Linux video at all); `arcanelantern_*`, `Erlla`, `RebornTGW`, `matheusbgodoi` — these are host-side
   PTP/patch utilities that do not reveal the camera's internal architecture; Fenestra — CC BY-NC-SA (ideas only).

---

## 1. Sony

### 1.1. ZV-E10 (BIONZ X, CXD90014/CXD900x0) — the official GPL dump

Repository: `<workspace>\mv10\sources\sony-zve10-gpl-2.02\` [SDK].

- Kernel: **Linux 3.0.27 + PREEMPT_RT (-rt106)** — `src\linux-kernel\linux-kernel\Makefile:1-5`
  (VERSION=3, PATCHLEVEL=0, SUBLEVEL=27) and `localversion-rt` = `-rt106` in
  `linux-kernel.tar.gz` (the full tree, 21 219 files; only the delta lies in `src\`).
- The extracted `.config` (copy: `<tmp>\z50-video\d3\sony-zve10-dot-config.txt`):
  `CONFIG_PREEMPT_RT_FULL=y`, `CONFIG_SMP=y`, `CONFIG_NR_CPUS=4`, `CONFIG_HZ=100`,
  `CONFIG_ARCH_CXD900X0=y`, `# CONFIG_FB is not set`, `# CONFIG_DRM is not set`,
  `# CONFIG_MEDIA_SUPPORT is not set`. The Linux side **does not touch video at all** — neither fbdev,
  nor V4L2. Enabled: networking (netfilter), USB host (rndis/cdc_ncm), evdev/uinput, AMBA-UART.
- Platform: `arch/arm/mach-cxd900x0/` — CPU_V7 + GIC + PL310 (L2!), SMP, PCIe,
  the kernel at the address `0x6000_0000`, DDR0 = 1 GiB + DDR1 = 256 MiB (Kconfig. The date offset `0x008000`).
  Mach-cxd90014 — Kconfig only (ARCH_CXD90014BASED, CPU_V7).
- **EJ** — Sony's proprietary subsystem (IOMMU-like addressing): `CONFIG_EJ=y`,
  `CONFIG_EJ_RCU_SONY=y`, `EJ_USE_DOMAINS`, `EJ_SIMPLE_ASID`, `EJ_MAX_CONCURRENT_255`,
  `EJ_USE_SUPERSECTION` (.config); on the A7M4 — `arch/arm64/Kconfig.ej` (`EJ_USE_FPSIMD`,
  `EJ_USE_EL3`, the cmdline by the physical address `0x400001000`) [CAM].
- **UDIF** — Sony's OSAL framework for drivers (`drivers/udif/`: bdev/cdev/device/driver/io/irq/malloc/proc,
  Kconfig: "OS abstraction layer, for Unified Driver Module (I/F)", the drivers register themselves
  on kernel threads with priorities) — an analog of our "service" layer, GPL-2.0 license [CAM].

Conclusion on the ZV-E10: even in Sony's GPL there is **no** codec and no display — playback/viewing
lives in the RTOS part. Architecturally, Linux = a service OS (the same decision as ours).

### 1.2. A7M4 / BIONZ XR (CXD90057) — GPL + RE by DavidBuchanan314

Repositories: `DavidBuchanan314_--_Sony-ILCE-7M4-Linux` (GPL-2.0) and
`DavidBuchanan314_--_ILCE-7M4-RE` (CC BY-SA 4.0 / various) [SDK].

- Kernel **Linux 4.9.337, arm64**: `linux-kernel\Makefile` (VERSION=4 … SUBLEVEL=337).
- **SoC BIONZ XR = 4 x Cortex-A35 (ARMv8-A64)** — `arch/arm64/boot/dts/cxd/cxd90057.dtsi:91-126`
  (4 nodes `cpu@0..3`, `compatible = "arm,cortex-a35", "arm,armv8"`, boot `spin-table`, GIC, L2).
  The A35 has NEON/FPU — but this is a different architecture, not directly applicable to our NEON-less A7.
- Peripherals in the DTSI: 5x UART, 2x designware-I2C, 5x PL022-SPI, dwc3-USB, 5x PCIe (RC+EP),
  arasan-sdhci (eMMC), SCU/syscon, SPACC crypto (`f7fc0000`). **No display, no codec, no ISP** —
  video is entirely outside Linux. `CONFIG_MEDIA_SUPPORT=m` in the defconfig is enabled only for the sake of the
  **USB webcam**: `CONFIG_USB_F_UVC=m`, `USB_GADGET=y` (`arch/arm64/configs/cxd90057_set_defconfig:1797-1813`
  and the gadget block) — the UVC gadget streams the live frame outward.
- Defconfig family: `cxd90057_{set,ice,ipv4,nfs}_{fpu,set}_defconfig` — 8 variants;
  the FPGA/FVP/QEMU DTS variants (`fvp.dts`, `qemu.dts`) — Sony itself emulates its kernel in QEMU/FVP [CAM].
- Memory (per the [`README.md`](README.md) of ILCE-7M4-RE, from `/proc/iomem` of a live camera): System RAM `0x4_00000000`,
  ctrlreg `f7000000`, eSRAM `fe000000` (16M), BootROM `ffff0000` (the key scrambling table
  at `ffff_b800`); the eMMC is encrypted with **AES-XTS** without a signature; a secret UART bootloader in the BootROM.
- The eMMC partition format — SDM2: `block/partitions/sdm2_partition_table.h`
  (`SDM_LABEL_MAGIC 0x36343238`, up to 30 partitions, the fields start/size/type/flag) — usable as
  a sample partition-table parser [CAM].
- `elpspacc/` — a driver + a userspace wrapper of the SPACC crypto accelerator (insidespur), GPL-2.0 [CAM].

Conclusion: in the BIONZ XR the video pipeline is also entirely in the RTOS/proprietary process (on the a1 II it is
the "camera main process" — see 1.3). Useful portable artifacts: the pattern "Linux = a service OS +
a UVC gadget for a webcam", the SDM2 parser, CARVE-OUT via EJ/IOMMU (the idea of reserving memory
for the codec through a specialized address translator — CMA/reserved-memory can play this role for us).

### 1.3. Other Sony repositories (a7m4/a6700/a1ii/… custom firmware, open gate)

`Erlla_--_sony-a7m4-custom-firmware`, `leogenot_*`, `matheusbgodoi_*`, `RebornTGW_--_Sony-Open-Gate-Lab`,
`arcanelantern_*`, `Hearts-Ace_*`, `Kagander_a6000-Mods`, `Itinerary200_a7m4-lut`,
`FreexFox_project-arcoiris`, `PrintStructor_*`, `Lost-week-1025_CXD90057-CST`, `Jimmy6Smiles_--_Sony-Alpha-Research`:

- These are **host-side** tools: firmware patchers (Python, FAT/diffs), PTP/SDIO control over USB,
  "open gate" RAM patches. They do not reveal the internals of the camera's video pipeline [CAM: README, directory structures].
- A useful exception: `Jimmy6Smiles_--_Sony-Alpha-Research` describes, on the α1 II, the chain
  "factory service → loading a library into the camera's main process → a resident extension with
  a native menu" — i.e. in the new BIONZ XR, extensibility goes **through injection into the main
  RTOS process**, not through Linux [CAM].
- The Sony emulators (`bionz-x-research`, `cokeenet_zve10-qemu`, `Lincan19540_--_fx30-*`) were analyzed in
  the previous research series ([`..\..\2026-12-04-EMULATOR-SOURCES-ITOGI-RU.md`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/isledovania/2026-12-04-EMULATOR-SOURCES-ITOGI-RU.md) §4.1): nobody reached the codec/recording;
  only the `bionz_jpeg.c` template "registers + guest memory + a codec on the host + IRQ" is useful.

---

## 2. Newer Nikon (EXPEED 7) and the WonderLantern emulators

### 2.1. Does Nikon EXPEED 7 have GPL/Linux

- **Yes, Nikon publishes the Z8 GPL sources**: the page [WEB] https://imaging.nikon.com/imaging/oss/en/download/Z8_v1.00.html
  offers `Z8_v1.00-GPL_sources.tar.xz` + a PDF of licenses (portal: https://imaging.nikon.com/imaging/oss/en).
  The contents of the archive are unknown to the maintainers (downloading is forbidden in this research series). **Recommendation: download
  it in the next series and check whether there is a Linux kernel there** (analogous to the Leica M11 §3.2, where both the RTOS and the kernel lie in the image). If yes — it is the first public EXPEED 7 Linux source [WEB].
- The local PIPA12344/WonderLantern repositories contain no Linux — all of them are patches of the RTOS image [CAM].

### 2.2. Fenestra Z8 (PIPA12344_Fenestra-Z8-C311-source) — an RTOS platform for extensions

- The core: a module platform for the Z8 C3.11: modules from the `FENESTRA/` folder on the card, a WLM SDK,
  [`docs/architecture.md`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/isledovania/2026-11-24-socionext-lcd/a2-emulator/ext/RdWing_z8-qemu/docs/architecture.md): the layers Core/Common-native/Platform-profile/Modules/Host-tools;
  a **binding registry** (`bindings`) with the ABI/version/address/reference firmware bytes; named
  services (`camera.display.scene`, `camera.video.h265`); PAGE/ACTION/SWITCH/… UI objects through
  the native composer; panic/debugging over USB. The core's license is **CC BY-NC-SA 4.0** (the code must not be taken),
  the module examples are GPL-3.0-only [CAM].
- The example `examples/h265/module.c` — H.265 bitrate control via the binding `camera.video.h265`
  (i.e. the EXPEED 7 video settings are exposed outward as services); `examples/prores`, `log_colour`,
  `framing` — similar. `NikonFirmwarePatch-04.18` (the same family): ProRes quality, pixel shift,
  Log3G10/RWG, S-Log3, WAV sound — all **data/code patches of the firmware**, without Linux [CAM].
- What we take: the architecture of "a registry of named bindings + capability bits + service messages
  through an exchanger with copying" — it fits well onto our IPC channel Linux↔(future) decoder.
  The code — only as documentation of ideas.

### 2.3. The Wave5 video-pipeline model in the WonderLantern emulators — the main reference

- **Decoder (Z8)**: `<workspace>\mv10\sources\WonderLantern_z8-qemu\qemu\nikon-wave5-decode.h`
  (146 lines, GPL-2.0-or-later, RdWing) — a host-side FFmpeg decoder (`avcodec`+`av_parser`),
  **two banks of 32 plane slots each** `WlVideoDecBuffer buffers[2][32]` (stride/interleaved/nv21),
  a command queue of depth 4 (`WL_DEC_COMMAND_DEPTH`), the flags `write_bus`, `display_flags`, POC ordering,
  a 32 MiB limit per frame [QEMU].
- **Guest protocol (Z8)**: `nikon-z8-wave5.h` (1042 lines): base `0x16010000`; the FIO handshake
  via `0x20`/`0x24` with a fixed list of offsets (`0x88f0…0xff00`); commands: `8`=CREATE
  (work buffer `0x114`/`0x118`, bitstream ring `0x11C`/`0x120`, queue depth `0x13C`), `0x40`=SEQ,
  `0x80`, `0x100`=DECODE (the result in `0x1E0` = counter<<16 | result), `0x8000`=stream feeding
  (the write index `0x11C`), `0x20`/`0x10`=destroy; completion — pending `0x30`, a mask, the
  instance bits `0x1E4/0x1E8/0x1FC` [QEMU].
- **Encoder (Z9/ZR)**: `WonderLantern_z9-qemu\qemu\nikon-z9-wave5.h` (714 lines) +
  `nikon-wave5-codec.h` (226 lines, x264/x265): the source planes `0x148+p*4`, strides `0x154`,
  format `0x158`, crop `0x134/0x138`, fps `0x174/0x178`, "ko−padding", AUD alignment of packets
  (the comment about the muxer: "Omitting it lets the mux overwrite VCL bytes at +7") [QEMU].
- The significance for us: (a) a sample of the decoder-driver state machine with two frame banks —
  **exactly the same "two input buffers" scheme that is visible in the Z50 driver** (`DECEVENT_H264BUFFER0/1_EMPTY`,
  the report [`..\..\2026-12-04-Z50-H264-PLAYBACK-RU.md`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/isledovania/2026-12-04-Z50-H264-PLAYBACK-RU.md)); (b) the technique "a real guest bitstream → a decoder
  on the host → finished planes in the guest RAM → IRQ" for testing our playback pipeline in QEMU;
  (c) the Wave5 registers themselves have no relation to our `0x24070000` block (a different generation).
- Comparison with the abaeyens EXPEED 6 model ([`..\..\2026-12-04-EMULATOR-SOURCES-ITOGI-RU.md`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/isledovania/2026-12-04-EMULATOR-SOURCES-ITOGI-RU.md) §3):
  the protocols differ (Wave5 has the FIO handshake and a command queue, EXPEED 6 has the status/ACK `0xC28/0xC30`
  and NAL rings), but the common skeleton "frames at addresses taken from registers + IRQ + a ready counter" is common.

### 2.4. The EXPEED 7 SoC — what is known

- The WonderLantern z9/zr-qemu model the platform as **"Four AArch64 CPUs, GIC"** [CAM: README z9-qemu].
- There is no public official description of the CPU; on the web — the teardown rumors "Socionext, GlobalFoundries
  22FDX FD-SOI, Cortex-A78AE + Mali" [WEB, not confirmed by a primary source] → we treat it as **[HYP]**.
- Not important for us: our kernel code is armv7 soft-float; EXPEED 7 — only an architecture reference.

---

## 3. Hasselblad, Leica, Pentax, Sigma, Fujifilm, Olympus, DJI and others

### 3.1. Hasselblad X2D II 100C — Android inside

- **Confirmation of Android**: `derrickyau9_--_Hasselblad-X2DII-ADB-Enable\README.md` — the camera
  answers `ro.product.device=eagle2_hb722`, the USB config `sys.usb.config=rndis,mass_storage,bulk,acm,adb`,
  the ADB keys are written to `/blackbox/system/adb/misc/adb/adb_keys`; enabling ADB via the factory
  diagnostic channel (the WeiCheng97 protocol). "eagle" — a Qualcomm platform [CAM+WEB, HYP on the SoC vendor].
- **The camera UI is QML/Qt**: `Jimmy6Smiles_--_Hasselblad-X2DII-400MP-Source\firmware\pixel-shift\1.2.2\ui\*.qml`
  (PixelShiftModeController.qml etc.) — the function interface is built in QML on top of the native UI [CAM].
- **MOD architecture**: `shared\backend-start.sh` (`#!/system/bin/sh`, SELinux `chcon u:object_r:sel_device:s0`,
  a sha256sum -c manifest, RAM directories `/dev/x2d2-*-v1/{jobs,cache,scratch}`, the check
  `pidof camera-service` and `grep capture-plugin.so /proc/$PID/maps`) + `backend_entry.c` —
  the functions register themselves in the factory `camera-service` and do not own the startup files [CAM].
- **Playback/zoom**: `src\zoom\zoom_server.c` — a local loopback HTTP server
  (`GET /region/x/y/w/h`, the response image/x-portable-pixmap, port 38407, TTL, strict checks),
  a QML client requests regions of the 400-Mp frame; `src\native-codec\nv16_window_read.h` — reading
  a tile from NV16 (4:2:2) with edge-replication at even coordinates [CAM].
- **X1D/X2D (older)**: the `.cim` firmware = AES-128 ECB, the key is in the SoC — no software attack
  possible (`Konamill-bot_--_x2d-cim-notes`, "Negative result"); the firmware diffs —
  `scanfsec_--_cim-diffs-public` [CAM].
- Portability: Android/Qt itself — no. The portable **patterns**: (a) "the heavy work — a resident daemon,
  the UI — a thin client"; (b) a loopback HTTP region server for zoom/panorama of large frames —
  it fits cheaply onto our Xvfb/VLC stack; (c) manifest files + RAM directories for extensions.

### 3.2. Leica M10/M11 — Milbeaut SC2000-class + a Linux kernel in the firmware

- **M11** (`matnetik_m11-firmware-notes`, MIT tools / CC docs): the unpacked image = 89 files;
  `docs\updater-internals.md:8-16`: **TOC #80 — the Stubby bootloader (Socionext)**; **TOC #84 — Linux kernel
  (loaded by Stubby)**; **TOC #86 — the main RTOS ~30 MiB**, the SoC — **Socionext Milbeaut
  "SC2000-class" (codename Ludwig)**; TOC #88 — the romfs of UI assets. The updater lives inside the RTOS,
  there is no independent recovery; the IMGP updates (color tables) are safe, CUST rewrites the RTOS [CAM].
- Significance: **the second check after Ricoh that on the SC2000 class an RTOS (the camera) and
  a Linux kernel (services) coexist**; Leica does not publish the kernel (for the Linux part, Leica has
  a separate GPL-obligations OSS page — not checked in this research series) [HYP].
- **M10** (`Issue421_leica-m10-toolkit`): a host-side toolkit (XPan/ASC/films/touch), the ASC hands out
  "hardware consumption plans", the native part is closed; it does not reveal the internal OS architecture [CAM].

### 3.3. Pentax/Ricoh — **the most important thing: the official GPL sources of the GR III and GR IV**

Repository `<workspace>\mv10\sources\ricoh-imaging_oss\` (GPL-2.0) [SDK]:

**GR III (firmware 2.21) = Linux 4.4.15** (`GRIII_221\linux-kernel-1.21.2\`):
- Platform **`arch/arm/mach-milbeaut/`**: Kconfig — `ARCH_M8M` (MB86S27a/M-8M) and `ARCH_MLB01`
  ("Milbeaut SC2000/MLB01 platform", ARM_ARCH_TIMER) + `milbeaut_evb.c`, `platsmp.c`,
  `pm_domains.c`, `snapshot.c`; DTS **`arch/arm/boot/dts/sc2000.dtsi`** (1109 lines,
  `compatible = "milbeaut,sc2000a"`, GIC, timers, pinctrl mlb01/cm0, 8x USIO-UART, eSDHCI 3.0/4.0,
  eMMC 5.0, 2x mb86s7x_hdmac, **2x `socionext,ipcu-device`**, sni-spi, PWM, cdns-NAND, ogma-Ethernet,
  USB3-dwc3 (`socionext,usb3mlb01`), EHCI/OHCI, USB2-device, PCIe) — this is the **native description
  of our SoC family** [SDK].
- **The RTOS bridge**: `drivers\mailbox\snrtos_ipcu.c` (mailbox_client → SN RTOS, rx/tx with
  completion), `drivers\mailbox\f_ipcu.c`, `ipcu_client.c`, `drivers\sniipcu\` (comm/drv/parts),
  **`drivers\block\ipcu.c`** — a block device on top of IPCU (Linaro 2016, Jassi Brar; shared
  memory `SHM_OFFSET_SIZE 0x8000`, uapi `sni_ipcu_parts.h`/`ipcu_userland.h`/`shared_mem.h`) [SDK].
- **Display**: `drivers\video\fbdev\socionext\` — `fdb.c` (479, the FDB framework: a parent device
  that fdb-drm/fb children can "adopt"), `disp8m-fb.c` (1310, the fbdev "DISP 2D Graphics Unit",
  the DT attribute `simple` → registration of a plain fbdev), `disp8m-dpi.c` (223, a DPI panel), `f_hdmi_tx14.c`
  (1367, an HDMI 1.4 head for MB86S70) — Linaro/Socionext 2013-2015, the M-8M generation (the ancestor of the display
  of M-10V) [SDK].
- Defconfigs: `milbeaut_defconfig` (EVB) enables **`CONFIG_MEDIA_SUPPORT=y`,
  V4L_PLATFORM/M2M_DRIVERS=y, `CONFIG_VIDEO_VIVID=m`, `CONFIG_DRM=y`, `CONFIG_DRM_SOCIONEXT_FDB=y`,
  `CONFIG_FB=y`, `CONFIG_FB_SOCIONEXT_FDB=y`, `CONFIG_FB_FDB_DISP8M=y`** — the proof that on
  this chip a full display/V4L2 stack existed in Linux (an EVB config, not a production one);
  the production `milbeaut_ricoh_*` (7 of them: BB/HM/PP_uartoff/r03010) — FB=y, but media is vivid only [SDK].
  Note: the DRM-FDB sources themselves are absent from the GPL dump (`drivers/gpu` is missing) — a delta release.
- **Bootloader**: `GRIII_221\stubby-1.21.2\` — the complete GPL source of **Socionext Stubby**
  (mb8ac0300/mb86s7x): loading Linux+DTB+initramfs from vfat/ext2/romfs, RSA/SHA1/SHA256 signatures,
  <36 KiB. This is the same Stubby as in the Leica M11 (TOC #80) [SDK].
- System (from `gr3x-fw-hack\docs\system.md` [CODE]): the GR III = **Poky 2.2 (Yocto)** on Linux 4.4,
  the daemons `camctld` (camera controller), `sysmgrd`, `netmgrd`, `bled`, `webapid` (CrowCpp), `usbd`,
  `mtpd`; the libraries `libcmfwk.so` (IPCU+mmap+shmem), `libshmem_manager.so`,
  `libcamera-controller.so`. A Docker run of their system runs into "shared memory (hardware access)
  and IPC are not working" — the camera part goes through IPCU [CAM].

**GR IV (firmware 1.21) = Linux 5.15.182 on M-10V** (`GRIV_121\linux-5.15.182\`) — **the same SoC class as the Z50**:
- `arch/arm/boot/dts/milbeaut-m10v.dtsi` (95 lines): **4 x Cortex-A7**, `socionext,sc2000a`,
  milbeaut-timer/usio-uart/mmio-sram+smp-sram; `sc2000.dtsi` (1111 lines, m10v-pinctrl,
  m10v-sdhci 3.0/4.0, emmc 5.0, hdmac, **ipcu-device**, sni-spi, PWM, hpnfc, ogma, USB3 dwc3,
  USB2, PCIe, sc2000a-i2c); **`sc2000-ricoh.dtsi`**: `snrtos0@0` reg `<0x1c251000 0x1000>,
  <0x4fe90000 0x32>`, `snrtos1@0` reg `<0x1c252000 0x1000>, <0x4fe90020 0x32>` — the IPCU channels
  to the SN RTOS [SDK].
- Drivers: `drivers\block\ipcu.c` (470 lines, the same Linaro code), `drivers\snihotplug`
  (SN hotplug — the control of coprocessors/domains), clk/dma/net/pinctrl/reset [SDK].
- `arch/arm/configs/milbeaut_ricoh_EG1_HM_defconfig` — **the name "EG1" matches our EG platform**
  (Z50 = EG C 2.60); the config: SMP, BLK_DEV_RAM, **`CONFIG_IPCU_FS=y`**, without MEDIA/DRM/FB —
  the GR IV Linux = a service OS (the card, MTP, networking), video in the RTOS [SDK].
- Also `hypoxic_gopro-HERO7` / `hypoxic_GP2-linux-4.19.124` (GoPro = D2) — the same block names
  SEN/SRO/B2B/STAT/PAS are there; not duplicating.

Conclusion on Pentax/Ricoh: **the best portable GPL material for the Z50** (details in §5). Important: at
Ricoh too, the video pipeline (sensor→ISP→codec→LCD) is in the RTOS — the DTS has neither a display, nor a codec; the GR III
Linux runs Yocto applications and networking.

### 3.4. Sigma fp — Ambarella, RAM mods

`lachgil_sigma-fp-lab`: RAM mods from the card (the RIGHT/UP menu), the M130/Open Gate/FHD120 modes —
patching of sensor modes; **an Ambarella SoC** → inside the Ambarella platform there is usually embedded Linux
[WEB], but the repository does not reveal the Linux internals; `gueipul_*` — LUT cosmetics [CAM+WEB].
For us — only the confirmation "open gate = a sensor mode + a menu patch", without code.

### 3.5. Fujifilm — RTOS, without Linux

`fujihack_fujihack` (GPL-3.0): C headers of the RTOS API (`src\ff_task.h`, `ff_screen.h`, `ff_io.h`,
`ff_ptp.h`), patches via USB, a PTP server, a recording limit. The X cameras — RTOS (without Linux); `ff_screen.h`
— drawing into an RTOS framebuffer [CAM]. Nothing for the Linux pipeline.

### 3.6. Olympus / OM System — an MN103 RTOS + an ARM coprocessor with Linux

`nsud-dev_olympus-firmware-notes` (MIT tools, CC docs) — the best open documentation of a "two-OS"
camera [CAM]:

- **TruePic VIII = MN103 cores (control) + an image engine (job programs) + an ARM coprocessor**
  (`docs\overview.md:38-41`, `docs\bodies\comparison-technical.md:22`):
  E-M5 III / E-M1 III / OM-5 — **Cortex-A9 NEON + Linux 4.4 (36 MiB of RAM, the rest of the memory through
  a slow uncached window)**; OM-5 II — Linux 5.10; **OM-1 / OM-1 II — 2 x Cortex-A53 + ARM
  Trusted Firmware + Linux 4.14**; PEN-F/E-M5 II — no ARM.
- The role of Linux: **only Wi-Fi/BLE + one piece of math** (`hhhr` — the High Res Shot matrices: a request
  of 48 bytes → a response of 112 bytes within <100 ms). Programs: `sccore` (supervisor+root shell), `isc_olnet`,
  `remocon`, `isc_cgi/isc_file`, `blebridge/bsa_server`. A root shell is built in (`:ccr`),
  the ARM can be loaded from an SD card (`arm load4`) [CAM].
- **The ISC mailbox**: 48 channels + 128 KiB of shared memory — a functional analog of our IPCU [CAM].
- **Display** (`docs\hardware\display.md`): the VSC controller `0x9C000000`, 0x4000 per channel
  (ch0 = TFT/EVF, ch1 = HDMI); the live-view plane addresses: Y → `+0x38`, C → `+0x3C`
  (`display_vscdrv_update_set_through_addr` 0x60194e50); **the histogram/zebra/peaking are hardware**
  (HIST1-3 `+0x244..+0x24C`, HILIGHT `+0x250..+0x25C`); the RAM pointer of the current frame `0xa26538c4+ch*0xe28`.
  The conclusion of their own researchers: "full frames — the work of the image engine; the ARM is fit for small data
  and networking" [CAM].
- For us: (a) a validation of the architecture "frames not through Linux"; (b) the structure of their display doc
  (registers + function names + event names) — a sample of how our future
  document on the GR layer/OSD0 should be formatted; (c) the idea of "heavy math on a Linux coprocessor via a mailbox".

### 3.7. Canon, DJI, the rest

- Canon — in the trees only the `ottokiksmaler` NX (Samsung) and third-party ones; the Canon EOS emulator was analyzed
  earlier (no codec). DJI/Osmo — not in the trees (GoPro = D2). For the Sony audit see §1.3.
- **Samsung NX1/NX500** (`ottokiksmaler_nx500_nx1_modding`) — **"full blown Linux distribution
  (Tizen) with shell, X, networking stack"**: X11 on the camera, telnet/FTP/gdb, scripts from SD,
  video bitrate/resolution mods, the DEVMODE commands DFMS/ST [CAM]. The closest commercial
  analog that ever existed of our "Linux + X on a camera"; their video mods are config patches (bitrate/limits), not drivers.
- **Phase One IQ4** — a Linux camera (the "Infinite Platform"), sources were published [WEB: getdpi thread]. Absent from the trees.

---

## 4. Open camera framework and common architectures

- `iampaulc_open-camera-firmware` — a container toolkit (not a runtime): the Lumix/Leica `UPD`
  (encMode 1 = MT19937-XOR, 2 = AES-128-CBC with a known key, 3 = 5-round AES + ECDSA P-256),
  the Fujifilm `.DAT` (Type 3-8, Method-4 LZSS), the Nikon `.bin` (XOR + `nkpack`); the confirmed
  models — old Lumix (Venus Engine MN103S), i.e. without Linux; GH6/GH7/S5II (the Linux generation
  of Lumix) are **not covered** [CAM].
- A summary of the common architectures across all analyzed cameras:
  1. **Two-OS "the RTOS holds the pixels, Linux holds the services"** — Sony, Ricoh, Leica M11,
     Olympus, (GoPro — D2). The exchange via mailbox/IPCU + shared memory.
  2. **A "Linux camera" (the UI entirely in Linux)** — GR III (Yocto+camctld), NX (Tizen+X11),
     X2D II (Android+QML+camera-service), Phase One IQ4. The video pipeline all the same — a proprietary
     daemon/the RTOS side; Linux draws the UI and gives commands.
  3. **Extensions**: (a) an image patch (NikonFirmwarePatch, E4_HQ_VID, Aristyo2006 Z50);
     (b) modules from the card (the Fenestra WLM, the WonderLantern Z6-"cores", the Sigma fp RAM mods);
     (c) injection into a service (the Sony α1 II, the Hasselblad capture-plugin.so);
     (d) a container manifest + RAM directories + sha256 (Hasselblad) — the most mature scheme.
  4. **Codec**: proprietary everywhere; in the emulators it is replaced by a host codec (the WonderLantern
     x264/x265/FFmpeg, the ma1co JPEG, the OpenIPC/qemu-bench). The driver interface is always
     "two-bank frame buffers + a command queue + IRQ + a ready counter" (the Z50 DECEVENT_*,
     the Wave5 buffers[2][32], the M10V h264_decode.c).

---

## 5. Synthesis: what is portable to our Linux 6.1 on M-10V (ranked)

The constraints of our pipeline: 2 x A7 without NEON, soft-float, CONFIG_MEDIA_SUPPORT/DRM disabled,
UI = Go+Xvfb→YYUV into OSD0 (the GR layer), VLC — in software, the decoder in EG (the RTOS side,
[`..\..\2026-12-04-Z50-H264-PLAYBACK-RU.md`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/isledovania/2026-12-04-Z50-H264-PLAYBACK-RU.md)).

**Top-3 portable pieces:**

1. **The Ricoh GR IV / GR III IPCU stack (GPL-2.0, Socionext/Linaro)** — the reference of "Linux ↔ SN RTOS"
   on our very own SoC class:
   - `<workspace>\mv10\sources\ricoh-imaging_oss\GRIV_121\linux-5.15.182\drivers\block\ipcu.c`
     (470 lines; a block device on top of IPCU, shared memory, uapi headers) and
     `...\GRIII_221\linux-kernel-1.21.2\drivers\mailbox\snrtos_ipcu.c`, `f_ipcu.c`,
     `ipcu_client.c`, `drivers\sniipcu\` — ready patterns of the "Linux asks the RTOS/codec" channel.
     Directly applicable to our task "Linux commands the EG decoder": if the Z50 from inside EG
     provides an IPCU-like service, this is a ready shape of the code (the license GPL-2.0 = compatible).
   - Our addresses are different (the GR IV ipcu `0x1C251000`, the Z50 peripherals `0x20-0x24xxxxxx`) — the
     code is address-independent (all bases from the DT).
2. **`drivers\video\fbdev\socionext\` (GPL-2.0, Linaro/Socionext)** — `fdb.c` + `disp8m-fb.c` +
   `disp8m-dpi.c`: the "FDB-parent + adopted children" framework, an fbdev with the DT flag `simple`,
   a DPI panel. A template for replacing our custom YYUV scan-out with a proper fbdev/DRM plane
   in Linux 6.1 (the M-8M generation, therefore — a template of the structure, not a Drop-in; the M-10V DISP differs).
3. **The WonderLantern Wave5 models (GPL-2.0-or-later)** —
   `WonderLantern_z8-qemu\qemu\nikon-wave5-decode.h` + `nikon-z8-wave5.h`: the state machine
   of the decoder (CREATE/FEED/DECODE/DESTROY, a queue of 4, banks 2x32, IRQ/counter) and the "decoder
   on the host" pattern for our QEMU — use as the skeleton of `z50-h264-decode.h` (our protocol `0x2407xxxx`
   from the abaeyens model and the decompiled code) and as the acceptance "decode in the emulator, check the frames" [QEMU].

**Further in descending order:**

4. **The DTS `sc2000*.dtsi` (GPL-2.0)** of the GR III/IV — the reference nodes of the mlb01 clocks, USIO-UART, eSDHCI/eMMC,
   HDMA, IPCU, dwc3 for cleaning up our DTS in Linux 6.1 (`<workspace>\линукс\` — only a cross-check of the
   compatibility names; `[CODE]`). Directly: the `socionext,mlb01-*` clocks and the `socionext,m8m-usio-uart` are already
   in mainline; our gain — to harmonize the node names / phantom clockings.
5. **The Sony A7M4: the UVC-gadget stack (GPL-2.0)** — `CONFIG_USB_F_UVC=m` + dwc3 in the defconfig
   `cxd90057_set_defconfig` and `arch/arm64/boot/dts/cxd/usb_*.dtsi`: if we want "the Z50 as
   a USB webcam" from Linux — a ready configuration reference (the A7 arm64 vs our armv7, but
   the gadget stack is architecturally the same).
6. **The Hasselblad zoom server (MIT? — `LICENSES/` in the repository, the code itself without an explicit SPDX; the pattern —
   free)** — the loopback HTTP "region → PPM" for zooming over large frames: an easy port to
   our player (VLC/Xvfb), `< 300 lines` of C in `src\zoom\zoom_server.c` [CAM].
7. **The nsud-dev Olympus documentation (MIT/CC)** — how to format our future "display/OSD" document
   and how to decompose "frame → Y/C planes → display registers → RAM pointer"; conceptually —
   our OSD0/GR layer is arranged the same way [CAM].
8. **The Stubby bootloader (GPL)** `GRIII_221\stubby-1.21.2\` — a reference of how the SoC family loads
   Linux+DTB+initramfs from a card/flash with signatures; useful when changing our boot path
   (careful: on the Z50 the boot chain is led by the Nikon EG).
9. **The Sony ZV-E10 RT kernel (GPL-2.0)** — an example of CONFIG_PREEMPT_RT_FULL on 4xA7/V7 with HZ=100: if
   the question of player jitter arises, we have a working sample of an RT configuration of the same v7 architecture
   (`<tmp>\z50-video\d3\sony-zve10-dot-config.txt`).

**Not portable (and why):**
- The Hasselblad Android/QML/SELinux stack — Android dependencies (`/system/camera-mods`, `camera-service`).
- Fenestra/WLM (CC BY-NC-SA 4.0) — a non-commercial license; ideas only.
- The Fujifilm RTOS API (fujihack), the MN103 of Olympus, the Venus MN103S of Lumix — different CPUs/RTOSes, Linux there
  does not touch video.
- The display/codec drivers from the GR III — the M-8M generation (MB86S27/70): the DISP8M registers do not match
  the M-10V display; port only structurally.
- The EXPEED 7 Wave5 registers — a different codec; our `0x24070000` block is protocol-wise different.
- The Samsung NX Tizen — the image is closed, the distribution is not distributed; only the fact "X11 on a camera
  was commercially successful".
- `arcanelantern_*`/`Erlla`/`RebornTGW`/`matheusbgodoi`/`Hearts-Ace` — host-side utilities; they do not reveal
  the Linux part inside the camera.

**The connection with D2 (a mention only):** the "RTOS→IPCU→Linux" architecture at GoPro and the IPCU streams
of `m10v_multimedia_server` — the same line as the GR IV `snrtos*@0` + `drivers/block/ipcu.c`; the Ricoh code
— the missing GPL link of this line on our SoC.

---

## 6. What was not found (honestly, with the list of what was checked)

1. **There is no ready-made Linux driver of a hardware H.264/HEVC decoder for EXPEED/Milbeaut/BIONZ**
   in any local tree or on the web (within this research series). Checked: the ZV-E10 .config
   (MEDIA/FB/DRM disabled), the A7M4 DTSI/defconfig (no display/codec nodes; media = the UVC gadget),
   the GR III/IV DTSI + defconfigs (no display/codec nodes), Fenestra/Z8 (the settings via RTOS services),
   WonderLantern (models of a host codec, not drivers).
2. **The contents of `Z8_v1.00-GPL_sources.tar.xz` are unknown** — downloading is forbidden; only
   the page [WEB] was checked. If there is a kernel there — re-check §0.3 in the next research series.
3. **The EXPEED 7 CPU model is not publicly confirmed** — only the "4 x AArch64" at WonderLantern [QEMU]
   and the teardown rumors of an A78AE [WEB/HYP].
4. **GoPro/DJI** — not my part (D2); from the non-overlapping: there are no DJI trees in sources at all.
5. **New-generation Panasonic (GH6/GH7/S5II, Linux)** — absent from the trees; `iampaulc`
   covers only the MN103S generation.
6. **Placeholder repositories**: `LuoStickmin_FAILED_RESEARCHING` (the very name is a negative
   result), `aiaadikari-glitch_coolpix-p600-re`, `daqwankoenig_nikon-p510-research`,
   `huwanduf_P7000-*` — the Coolpix generation without Linux; did not crack deeper (low priority,
   the protocols of the RTOS era).
7. **The codec in the GR III playback pipeline** — how exactly the Yocto camctld plays video (the GR III
   can play its own AVI/MP4) is not revealed: the Linux part has only the webapid/mtpd file services;
   most likely the rendering is in the RTOS [HYP]. A point of a future check via the gr3x-fw-hack docker mocks.

---

## 7. Files and links

### Local key files (all paths absolute)
- Sony ZV-E10 GPL: `<workspace>\mv10\sources\sony-zve10-gpl-2.02\linux-kernel.tar.gz`
  (the full tree), `...\src\linux-kernel\linux-kernel\Makefile`, `...\arch\arm\mach-cxd900x0\`,
  `...\drivers\udif\`; the extracted .config: `<tmp>\z50-video\d3\sony-zve10-dot-config.txt`
- Sony A7M4 GPL: `<workspace>\mv10\sources\DavidBuchanan314_--_Sony-ILCE-7M4-Linux\linux-kernel\`
  (`Makefile`, `arch\arm64\boot\dts\cxd\cxd90057.dtsi`, `arch\arm64\configs\cxd90057_*_defconfig`,
  `block\partitions\sdm2_partition_table.h`, `arch\arm64\Kconfig.ej`), `elpspacc\`
- Sony A7M4 RE: `<workspace>\mv10\sources\DavidBuchanan314_--_ILCE-7M4-RE\README.md`
- Fenestra Z8: `<workspace>\mv10\sources\PIPA12344_Fenestra-Z8-C311-source\docs\architecture.md`,
  `examples\h265\module.c`
- NikonFirmwarePatch: `<workspace>\mv10\sources\PIPA12344_NikonFirmwarePatch-04.18\README.md`
- The Wave5 models: `<workspace>\mv10\sources\WonderLantern_z8-qemu\qemu\nikon-wave5-decode.h`,
  `...\nikon-z8-wave5.h`, `<workspace>\mv10\sources\WonderLantern_z9-qemu\qemu\nikon-z9-wave5.h`,
  `...\nikon-wave5-codec.h`
- Hasselblad: `<workspace>\mv10\sources\derrickyau9_--_Hasselblad-X2DII-ADB-Enable\README.md`,
  `<workspace>\mv10\sources\Jimmy6Smiles_--_Hasselblad-X2DII-400MP-Source\firmware\pixel-shift\1.2.2\`
  (`ui\*.qml`, `shared\backend-start.sh`, `src\zoom\zoom_server.c`, `src\native-codec\nv16_window_read.h`)
- Leica M11: `<workspace>\mv10\sources\matnetik_m11-firmware-notes\docs\updater-internals.md`
- Ricoh GR III: `<workspace>\mv10\sources\ricoh-imaging_oss\GRIII_221\linux-kernel-1.21.2\`
  (`arch\arm\mach-milbeaut\`, `arch\arm\boot\dts\sc2000.dtsi`,
  `drivers\video\fbdev\socionext\{fdb.c,disp8m-fb.c,disp8m-dpi.c,f_hdmi_tx14.c}`,
  `drivers\mailbox\{snrtos_ipcu.c,f_ipcu.c,ipcu_client.c}`, `drivers\sniipcu\`,
  `drivers\block\ipcu.c`, `arch\arm\configs\milbeaut_ricoh_*.defconfig`),
  `GRIII_221\stubby-1.21.2\`
- Ricoh GR IV: `<workspace>\mv10\sources\ricoh-imaging_oss\GRIV_121\linux-5.15.182\`
  (`arch\arm\boot\dts\{milbeaut-m10v.dtsi,sc2000.dtsi,sc2000-ricoh.dtsi}`,
  `drivers\block\ipcu.c`, `drivers\snihotplug`, `arch\arm\configs\milbeaut_ricoh_EG1_HM_defconfig`)
- The GR III system: `<workspace>\mv10\sources\gr3x-fw-hack\docs\system.md`
- Olympus: `<workspace>\mv10\sources\nsud-dev_olympus-firmware-notes\docs\overview.md`,
  `docs\hardware\arm-coprocessor.md`, `docs\hardware\display.md`
- Samsung NX: `<workspace>\mv10\sources\ottokiksmaler_nx500_nx1_modding\README.md`
- Fujifilm: `<workspace>\mv10\sources\fujihack_fujihack\src\ff_task.h` and others.
- Sigma: `<workspace>\mv10\sources\lachgil_sigma-fp-lab\README.md`
- The containers toolkit: `<workspace>\mv10\sources\iampaulc_open-camera-firmware\README.md`

### Web (all opened 2026-12-04)
- The Sony GPL portal: https://www.sony.net/products/Linux
- The Nikon OSS portal: https://imaging.nikon.com/imaging/oss/en ; Z8: https://imaging.nikon.com/imaging/oss/en/download/Z8_v1.00.html
- The Milbeaut M10V/SC2000 mainline patches: https://lkml.iu.edu/1902.2/02222.html ,
  https://lkml.rescloud.iu.edu/hypermail/linux/kernel/1903.0/01378.html
- Socionext SC2000 (PDF): https://socionextus.com/wp-content/uploads/2017/07/SC2000__SNA-Info_high-res-.pdf
- GR III(X) research: https://hackaday.io/project/191721-ricoh-griiix-firmware-exploration-and-hacking ;
  https://github.com/hhornbacher/gr3x-fw-hack ; the DPReview thread (Poky 2.2):
  https://www.dpreview.com/forums/threads/ricoh-gr3-x-firmware-reversing-hacking-effort.4717276
- Sigma fp: https://camerafirmwarehacks.com/sigma ; (Ambarella — an EOSHD/fpSup thread, asserted in the source,
  not confirmed by direct evidence — [HYP])
- Phase One IQ4 Linux (a discussion of the GPL sources): https://www.getdpi.com/forum/index.php?threads/phase-one-iq4-linux-source-code.73315/page-2
- Samsung NX (the primary sources from the local README): https://www.dpreview.com/forums/thread/3964253
- (Context from the previous research series: the EXPEED 6/7 encoder models — see [`..\..\2026-12-04-EMULATOR-SOURCES-ITOGI-RU.md`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/isledovania/2026-12-04-EMULATOR-SOURCES-ITOGI-RU.md) §9.)

## Provenance

- `<workspace>` — the research workspace [`Z:\proshivka`](https://github.com/n510z/z50-open-gate/blob/main/collection/README.md) (not included in the repository); `<tmp>` — the workstation's temporary directory `C:\tmp`.
