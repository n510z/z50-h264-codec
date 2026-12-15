# D2: Linux в вендорских изделиях на Milbeaut — инвентарь медиа-драйверов, схемы видеовоспроизведения, переносимость

[English version](d2-vendor-linux-report.md)

> Архивный документ. Первоисточник: [`Z:\proshivka\isledovania\2026-12-04-video-playback\d2-vendor-linux\REPORT-RU.md`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/isledovania/2026-12-04-video-playback/d2-vendor-linux/REPORT-RU.md), 2026-12-04.


Дата: 2026-12-04. Агент D2. Только чтение локальных деревьев `<workspace>\mv10\sources\` + ограниченный веб.
Пометки: [CAM] камера, [CODE] наши код/конфиги, [SDK] вендорские исходники (путь+строка), [HYP] гипотеза, [WEB] веб (URL).
Ничего не запускалось и не прошивалось; репозитории читались как данные.

---

## §0. Короткие ответы

1. **Готового Linux-драйвера H.264/H.265-декодера для Milbeaut не существует нигде** — ни в GoPro (GP1 4.4 / GP2 4.19 / HERO10 karine), ни в BSP Socionext m10v_mono 4.4.15, ни в Ricoh GR III (4.4.15) / GR IV (5.15.182), ни в mainline (апстрим только clk/dma/uart/sdhci/spi/i2c/pinctrl/reset/pwm/usb/pci/iio). [SDK] аудит §1-§2; [WEB] LKML 2019 серия — только базовый SoC-саппорт.
2. **«Видео-ядро» (видеотракт) во ВСЕХ изделиях принадлежит RTOS, а не Linux.** Linux на M10V — «сервисный сопроцессор»: сеть, Wi-Fi/BLE, USB/MTP, SD-маунт, веб-API. Кадры/потоки RTOS отдаёт Linux через IPCU (mailbox + разделяемая DDR), Linux их стримит (RTSP/JPEG/HTTP) или показывает через IPCU-фреймбуфер на GR-слое дисплея. Полные доказательства в §3.
3. **Топ-3 переносимых куска в наше ядро 6.1** (подробности и оценки §4):
   - (а) IPCU-стек: `drivers/sniipcu/` (1250 строк) + `drivers/block/ipcu.c` (458) + `fs/ipcufs.c` — мост Linux<->RTOS; ключ к схеме «декодирование родным RTOS-кодеком камеры, отображение в нашем Linux»;
   - (б) `drivers/video/fbdev/mlb_ipcu_fb.c` (3439 строк, GPL, Socionext/Linaro) — fbdev на GR/DCORE того же дисплеевого блока, что наш JDS DISP (RGBA8888/RGBA4444, pan, vsync-триггер, 10 аппаратных area-спрайтов, аппаратный expand-скейлинг, R2Y/YCAL/CBCAL-конверсии в DCORE);
   - (в) `drivers/video/fbdev/socionext/disp8m-fb.c` (1310 строк) — классический fbdev: MAIN=YVYU (видео-слой!), OSD0/OSD1=ARGB8888/XRGB, `pan_display`+`completion vsync` — прямой перенос на наш скан-аут (уже проверено ранее: регистры совпадают с нашими GRIDT/GRIPO/GRY2R на 0x20146xxx).
4. **Адреса периферии M10V у вендоров НЕ совпадают с картой Z50** (GIC 0x1d001000 vs наши 0x04301000 и т.д.) — см. §2. Вендорские DTS = структурная карта (какие блоки есть, layout регистров, свойства), но НЕ адресная. Относительный layout дисплея (DCORE → GR0 → GR1, +0x1000) у вендоров совпадает с нашим (0x20144000 → 0x20146000 → 0x20147000) [SDK+CODE].
5. **HERO7 Silver = Qualcomm APQ8053 (Venus-кодек в Linux), а HERO6/HERO7 Black = SC2000A (Tavarua/Chopes) — тот же кристалл, что Z50-класс.** Единственное найденное «видео в Linux» на M10V-классе — это НЕ аппаратный декодер, а: RTSP-рестриминг H264-потока от RTOS (killsmm), IPCU-fb вывод кадров от RTOS (BSP/GR III HDMI), и Qualcomm-Venus на другом SoC (HERO7 Silver, для сравнения).
6. Звук: в Linux-части M10V-изделий аудио-драйверов нет вообще (AUM0..AUM5 — клоки RTOS). У GR4-DOOM мода «No sound» явно задокументировано.

---

## §1. Инвентарь медиа-драйверов по деревьям

### 1.1 `hypoxic_GP2-linux-4.19.124` (GoPro GP2 / HERO8-10, ядро 4.19.124)

Полный список Milbeaut-файлов: `git ls-files | grep milbeaut` → 60+ файлов. Медиа/дисплей/звук: **отсутствуют** (drivers/media = стоковые 4.19, без socionext; drivers/video/fbdev = стоковые; sound/soc без socionext).

| Драйвер | Блок | config | Примечание |
|---|---|---|---|
| drivers/clk/clk-milbeaut.c | CCU 0x1d021000 | M10V_CCU | mainline |
| drivers/clocksource/timer-milbeaut.c | 0x1e000050, IRQ91 | | mainline |
| drivers/dma/milbeaut_hdmac.c | 0x1e100000/110000, IRQ124-139 | | mainline |
| drivers/dma/milbeaut-xdmac.c | 0x1c250000, IRQ17-20 | | mainline |
| drivers/mmc/host/sdhci-milbeaut.c | 0x1b000000/010000/020000, IRQ273/265/268+271 | | mainline |
| drivers/tty/serial/milbeaut_usio.c | 0x1e700000..070, IRQ140-155 | | mainline |
| drivers/i2c/busses/i2c-milbeaut.c | 0x1e003000/3400/3800, IRQ101-103 | | в 4.19 уже есть |
| drivers/spi/spi-milbeaut.c | 0x1e800000+, IRQ156-158 | | |
| drivers/pwm/pwm-milbeaut.c | 0x1e001000..1c00+0x1e12..15, IRQ110-117 | | |
| drivers/reset/reset-milbeaut.c | 0x1b110000 | | |
| drivers/pinctrl/pinctrl-milbeaut.c | 0x1d022000 | | |
| drivers/usb/dwc3/dwc3-milbeaut.c | 0x19c00000, IRQ264 | | |
| drivers/pci/controller/dwc/pcie-milbeaut.c | 0x19150000, IRQ243/245 | | |
| drivers/iio/counter/milbeaut-timer64.c, milbeaut-updown* | 0x1e000100 | | |
| drivers/platform/milbeaut/{cclogic,milbeaut_exsint,milbeaut_misctop} | 0x1b110f00 и пр. | | exsint IRQ281 |
| drivers/bus/milbeaut_noc.c | NoC | uapi | |
| **drivers/sniipcu/** (sni_ipcu_drv.c 449, sni_ipcu_comm.c 179, sni_ipcu_parts.c 618, shared_mem/) | IPCU mailbox 0x1c251000/0x1c252000 | CONFIG_SNI_IPCU | GPL v2, IPCU Linux<->RTOS |
| **drivers/block/ipcu.c** (458) | IPCU vblk | CONFIG_IPCU_VBLK | блочное устройство поверх IPCU |
| **fs/ipcufs.c** | IPCU FS | CONFIG_IPCU_FS | «remote filesystem proxy» — файлы отдаёт RTOS |
| drivers/snidsp/ (sni_dsp_ipcu_*) | DSP поверх IPCU | | CV-DSP (не аудио) |

DTS: `arch/arm/boot/dts/milbeaut-m10v.dtsi` (compatible "socionext,sc2000a" — строка 11; IPCU-узлы строки 238-246), evb/evb-vbd/bsp_evb; arm64: `milbeaut-karine.dtsi`/m20v (Cortex-A53, GIC-v3) — HERO10; карта узлов — в `EXTRACT-m10v-dts-map.md`.
defconfig: `arch/arm/configs/milbeaut_m10v_defconfig` строки 194-209 (MEDIA = UVC+vivid), 347 IPCU_FS, 374 SNI_IPCU; **FB=y без драйвера, SOUND нет** (полный разбор в `EXTRACT-defconfigs-media.md`).
Bindings: `Documentation/devicetree/bindings/sniipcu/socionext,ipcu-device.txt` — протокол mailbox (dst-unit/dst-mb/src-int-ch/dst-int-ch/direction=send|recv).

### 1.2 `hypoxic_gopro-HERO7` (дампы, не ядро; 39 файлов)

- `silver/45_dtbdump_GoPro._APQ8053_Tasmania.dts` — **HERO7 Silver = Qualcomm APQ8053**: venus-кодек в Linux (`qcom,venus@1de0000`, строки 8903+, HFI, venus_fw/venus_sec_bitstream CMA-пулы, строки 3050-3204), MDSS-дисплей (`qcom,gcc-mdss-8953`, строка 6513). Это единственное в выборке «аппаратное видео под Linux», но на НЕ-Milbeaut SoC.
- HERO6 «Tavarua» и HERO7 Black «Chopes» = **Socionext SC2000A EVB w/ RTOS VBD** (`h6vsh7compare`: «Socionext SC2000A EVB», ttyUSI0/1 MMIO 0x1e700010/0x1e700000, devmem 0x28828240).
- `dmesg`: Linux 4.4.15 SMP PREEMPT, `root=/dev/nandblk` (корень из RTOS через IPCU), `console=ttyUSI0`; kernel-треды `[ipcufs_recv]`, `[vblk_recv]` (`ps` строки 21, 69).
- `ps`: userspace GoPro — `gpChpIpc, gpChpTestChannel, gpUsb, gpCamApi, gpNet, babyblue, gpBtMan, gpAth, gpUdp, gpPlatform, gpHttpServer, gpControlD, gpBleSdkD, gpTunnelD, womDaemon` + busybox/finit. Никаких медиа-плееров.
- `rtos_tasks`: RTOS-треды тракта — `H265SRCN` (H265 source/encode!), `CAP_CTRL, SYNCCTRL, SEN_INT/VD/HD/IF0-3, LTM_*, CNR_OTF, PAS_*, B2B*, SRO1/2, STAT_INT` (ISP-конвейер) — весь видеотракт в RTOS.
- `rtos_boot`: строки 1056-1066 `init_playback, init_disp_lcd, init_disp_hdmi, init_disp_ext_av/ext_lcd`; строки 1171-1198 `Open Module[8..11] AV_MOD_HANDLE_DISPLAY_LCD/HDMI/EXT_LCD/CVBS` — воспроизведение и все дисплеи открывает RTOS.

### 1.3 `m10v_mono` (BSP Socionext: linux-4.4.15 + ca7_rtos + app)

Ядро: каталог drivers — `block clk clocksource dma i2c input mailbox mmc net pci pinctrl reset sniipcu spi tty uio usb video`. **drivers/media отсутствует** — V4L2-драйверов кодека/JPEG нет.

| Файл | Строк | Что это |
|---|---|---|
| drivers/video/fbdev/mlb_ipcu_fb.c | 3439 | **fbdev для SC2000A** (compatible "socionext,sni-gr"): DCORE-регистры дисплея (DISP_DCORE_TRIG 0x200, VCYC 0x308, OHSIZE 0x32C, R2Y 0x490, YCAL 0x4B0, CBCAL 0x4BC, CLIP...), кадры приходят от RTOS по IPCU (mailbox + физадрес `input_image_ph_address`), IFMT_RGBA8888=0 / IFMT_RGBA4444=2 (строки 104-105), FBIOSWITCH_GR_SETTING, 10 area |
| drivers/video/fbdev/socionext/disp8m-fb.c | 1310 | legacy-драйвер для **M8M/MB86S7x** (Kconfig: «used in Socionext mb86s27»), Linaro fdb-framework; 3 fb: OSD0/OSD1 = DRM_FORMAT_ARGB8888/XRGB8888, MAIN = DRM_FORMAT_YVYU (строки 78-91); vsync/flip completion |
| drivers/video/fbdev/socionext/f_hdmi_tx14.c | 1367 | HDMI TX 1.4 (MB86S70) |
| drivers/video/fbdev/socionext/disp8m-dpi.c | 223 | DPI-панель |
| drivers/video/fbdev/socionext/fdb.c | 479 | fdb «framebuffer display bridge» helper |
| drivers/sniipcu/* + drivers/block/ipcu.c | ~1700 | IPCU (как в GP2) |

DTS `arch/arm/boot/dts/sc2000.dtsi` (compatible "milbeaut,sc2000a"): fb_gr00/gr01 (LCD dcore 0x28905000, строки 1006-1097), fb_gr10/gr11 (HDMI dcore 0x28901000, строки 1091-1121); xdmac 0x1c250000 IRQ17-20 (строки 671-680); IPCU 0x1c251000/0x1c252000 + shmem 0x4fe90000 (строки 716-723). Полная карта — `EXTRACT-m10v-dts-map.md`.

Приложения (`app/`):
- `m10v_HDMI_UI` — Qt/Embedded (QWSServer, `main.cpp:17` прозрачный фон), **статичный UI из PNG-ресурсов** (камера/видео-иконки, SD-статус, GPS, подписи разрешений), сообщения приходят по ZeroMQ (`-lzmq -lsodium`, файл `qte-fthdmi.pro`); **видео оно не рисует**.
- `m10v_multimedia_server` (= публичный `killsmm_m10v_multimedia_server`, см. §3.4) — приём от RTOS потоков VIDEO/AUDIO/RAW/YUV/JPG/META по IPCU555, live555 RTSP-сервер, JPEG/YUV-capture, MediaRecorder, SEI-encoder GPS.
- `vue-app` — веб-панель (Vue) к серверу.

### 1.4 `linux-mainline-milbeaut` и `linux-mainline-analogs-8d7fe988`

- Первое — набор из 10 файлов, ушедших в mainline: `clk-milbeaut.c, milbeaut-hdmac.c, milbeaut-xdmac.c, milbeaut_usio.c, sdhci-milbeaut.c, timer-milbeaut.c, platsmp.c, milbeaut-m10v.dtsi, milbeaut-m10v-evb.dts, uniphier-sd.c`. **Медиа/дисплей не апстримлены.** [SDK]
- Второе — наша справочная подборка (SOURCES.md): exynos_drm_fimd (окна дисплея), dw-mipi-dsi (тот же IP, что 0x2014C000 Z50), clk/reset/pwm-аналоги. [CODE]

### 1.5 `ricoh-imaging_oss` — GR III (GRIII_221/linux-kernel-1.21.2 = 4.4.15) и GR IV (GRIV_121/linux-5.15.182)

GR III: тот же BSP-базис, что m10v_mono (sc2000.dtsi), + платы `mlb01-ricoh-GRIII_BB/HM/PP_uartoff/evb/hdk/r03010.dts`. fbdev-файлы те же (mlb_ipcu_fb.c 3508 строк + socionext/disp8m-*). Важно:
- В `sc2000.dtsi` Ricoh **fb_gr00/fb_gr01 (LCD GR) = status "disabled"** (строки 1006-1090); в `mlb01-evb-rtos.dtsi` включён только `fb_gr10` (HDMI GR0, 0x28902000) с паттернами fhd-vga/fhd/4k и `draw_addrss = <0xA962C000>` (фикс. физадрес кадра от RTOS), `fb_common` IPCU unit1 ch5/4 (строки 493-640).
- В продуктовом defconfig `milbeaut_ricoh_GRIII_HM_defconfig` строка **`# CONFIG_FB=y` закомментирована** — Linux GR III вообще без fbdev.
- GIC black-list в платах (`GRIII_BB.dts:14`): Linux владеет только SPI 141/143/149/151 (usio-BLE/терминал), 261-265 (IPCU и пр.), 273/274 (WiFi SDIO) — всё остальное (включая весь видеотракт) отдано RTOS.
- Daemons GR III (из `gr3x-fw-hack/docs/system.md` [SDK]): camctld, sysmgrd, netmgrd, bled, webapid (CrowCpp), usbd, mtpd; библиотеки libshmem_manager.so, libcmfwk.so (IPCU), libcamera-controller.so. Yocto Poky 2.2.

GR IV (5.15.182): ещё аскетичнее — drivers: `block clk dma i2c mmc net pinctrl reset snihotplug spi tty usb` (нет video/нет fbdev); defconfig 302 строки, `# CONFIG_FB=y` и `# CONFIG_MEDIA_SUPPORT=y` закомментированы; SNI_IPCU/IPCС_FS=y. DTS `sc2000-ricoh.dtsi` — полная карта без дисплея/кодека (см. extract). Linux-память GR IV = 160 МБ из 2 ГБ (0x40000000-0x43000000 + 0x44f00000-0x4bf00000), RTOS на 0x53000000 [SDK radium-wang docs/firmware-and-shutdown-image-research.md:40-46].
Сравнение 4.4.15 → 5.15.182: апгрейд ядра НЕ принёс медиа-драйверов; GR IV урезал ядро сильнее (fbdev выпилен вовсе). Вывод: даже новый вендорский Linux 5.15 на M10V не имеет видеотракта.

### 1.6 `killsmm_m10v_multimedia_server` и `killsmm_m10v_qt_host_controller`

- multimedia_server (= `m10v_mono/app/m10v_multimedia_server`, README на китайском; перевод: «служба, работающая на M10V, принимает видеопотоки и изображения, возвращаемые RTOS»): `src/live555_server.cpp` — RTSP (live555), `src/ipcu555_subsession.cpp:11` — `H264VideoStreamDiscreteFramer` → `H264VideoRTPSink` (H264 элементарный поток ОТ RTOS, Linux только пакует в RTP); `src/ipcu_stream.c` — команды RTOS (`start_preview/start_record/capture_pic/set_resolution/set_jpeg_quality`, enum `E_FJ_MOVIE_VIDEO_SIZE_*` 320x240..5472x3648); `include/stream_receiver.h` — типы потоков VIDEO=0x100/AUDIO=0x200/RAW=0x300/YUV=0x400/JPG=0x500/META=0x10000; GPS SEI-инъекция в H264 (`sei_encoder`).
- qt_host_controller — настольный Qt-клиент: HTTP API к камере (httpcameracontroller.cpp: camera_if_direct/sync_time/ae_mode/iso/shutter/digital_zoom...), QMediaPlayer в mainwindow, filedownloader. Кодек на хосте — не на камере.

### 1.7 Прочие кандидаты — проверка «это Milbeaut?»

| Репозиторий | SoC/платформа | Вердикт |
|---|---|---|
| `soralis0912_MB8AC031-CFW` | Fujitsu MB8AC031/MB8AC018 (тюнеры PIX-DT295/GV-M2TV), FR30+ARM, своё FW без Linux | Milbeaut-семейство, но ТВ-тюнер, не наш класс |
| `ea_bosch_headunit_root` | Nissan/Bosch lcn2kai: ARM11 MPCore 400MHz, RbcmRTOS + Linux-guest, реестр сервисов, message-queue IPC RTOS<->Linux | НЕ Milbeaut; полезен как паттерн ASMP RTOS+Linux (rtos_interaction.md) |
| `keowu_--_sjcam` | SJCAM SJ4000 Air = Allwinner V3, Android 4.4 + MiniGUI + Binder (sdv) | НЕ Milbeaut |
| `aiaadikari-glitch_coolpix-p600-re` | Coolpix P600 = Zoran COACH, MIPS32 LE, ThreadX+Linux | НЕ Milbeaut |
| `huwanduf_P7000-SCN-Firmware` | Coolpix P7000, мод SCN-сцен (SCN = scene, не SoC) | НЕ Milbeaut |
| `overscanindustries_koma` | Ricoh GR DIGITAL 2005 (не M10V), tethered live view/webcam | НЕ наш класс |
| `19h_ida-uniphier-ipp` | Panasonic UniPhier IPP (e_machine 0x1040) дизассемблер | НЕ Milbeaut (UniPhier) |
| `zhaoo_m10v` | «M10V — верстак (workbench) кастомизации прошивок Ricoh GR»: генератор мод-прошивок GR III/IIIx/GR IV/GR II | GR-семейство = M10V; RTOS-патчи, Linux не трогает |
| `23202_goprofw` | GoPro (8K60-модель, GPRO-контейнер 257 МБ): «8K60 ограничен не Linux и не конфигами, а зашифрованным RTOS-образом p2»; Linux-стор identical между версиями FW; Yocto rootfs, usr/local/gopro/etc/<model>/settings.json | GoPro = Milbeaut [SDK README] |
| `GoPro-Research` | дампы HERO6-11: HERO10 = «Socionext KARINE EVB» 4.19.124 [SDK dmesg.txt]; RTOS clock-select команды: EMMC/SDIO/DIPIXELCLK0/1/FAPCLK/GPU2D/JPEG/NETR/HEVCC0/HEVCB0/HEVCB1/HEVCBP/NPSEL/NPCLK/AP0-3/APCLK0-3/NETAU/AUM0-5 — все медиа-клоки под RTOS [SDK "rtos socionext FJ commands...txt"]; ps HERO10: те же gp* демоны, gpHttpServer 320 МБ VSZ | главный референс M20V |
| `cqkking_ricoh-gr4-4k-mod` | мод прошивки GR IV: 3K (3072x1728) H264 48 Мбит/с — патчи RTOS: SelectSensorDriveMode 0x5365693c, LiveViewMovieSetup 0x5365A718, MovieRecordTable slots, выравненные Y/UV буферы (5.31М Y + 2.65М UV), «Hardware VPU Macroblock Grid 192x108 MB (0x5100)», SPS Level 5.1 | доказывает: VPU SC2000A-класса кодирует 3K/48Мбит; управление — RTOS-функции 0x53xxxxxx |
| `Nielk74_ricoh-gr3-doom` | DOOM на GR III fw 2.10: патч fwdc239b.bin; `tools/gr3_doom.c:179 gr3_blit()` — запись u32-пикселей в канвас live-view RTOS (дескриптор, адрес 0x40000000..0xC0000000); «рисует только на live-view канвасе» | моды GR = RTOS-поверхности, НЕ Linux /dev/fb0 |
| `lemonadesaltbagel_GR4-DOOM` | README: «No sound. The game is silent.» | звук в RTOS-модах недоступен так же просто |
| `radium-wang_ricoh-gr4-*` | GR IV: FDT compatible milbeaut,sc2000a, Linux 160 МБ, мост `lcmd`→`ExecLinuxCommand`→sysmgrd (popen) — RTOS шлёт команды в Linux shell; getty ttyUSI0, rc.local ttyUSI1 | RTOS→Linux командный мост |
| `gr3x-fw-hack` | GR III: анализ camctld/sysmgrd/webapid, cwe_checker, EMBA | Linux-userspace GR III — сервисный |
| `aa2246740_projectricoh`, `nils-fl_RicohGR`, `ahonn_GRKit`, `idontknownihil_gr3-film-mods`, `caioluders_gr3x-lain-edition`, `cqkking_ricoh-gr4-{ai-af,hlg}` | GR-моды того же семейства (RTOS-патчи/SD-моды) | без Linux-медиа |
| `ADCDS_gopro-root`, `KonradIT_gopro-firmware-archive`, `gopro_OpenGoPro` | root-пакеты/архив прошивок/OpenGoPro HTTP-WS API | без новых медиа-фактов (см. прошлые отчёты) |

---

## §2. Карта периферии M10V из вендорских DTS и сверка с Z50

Полная таблица узлов — `EXTRACT-m10v-dts-map.md` (рядом с отчётом). Ключевое:

1. Все вендорские DTS: `compatible = "milbeaut,sc2000a"/"socionext,sc2000a"` — GoPro HERO6/7 Black, BSP, GR III, GR IV. Это подтверждает, что Z50-класс (EXPEED 6 = SC2000A) — тот же кристалл-семейство.
2. **Абсолютные базы НЕ совпадают с нашей картой Z50**: GIC 0x1d001000 (у нас 0x04301000), UART 0x1e700010 (наш 0x2C090020), SD 0x1b000000-0x1b020000 (наши 0x2A100000/0x2A200000), USB 0x19c00000 (наш 0x2AA00000), DISP DCORE 0x28905000/0x28901000 (наши 0x20144000/0x20140000). => Вендорские DTS использовать как **структурную** карту (какие блоки, layout, свойства драйверов), а не как адресную. Возможные причины: другая ревизия интерконнекта/SKU M10V [HYP].
3. **Относительный layout дисплея совпадает**: у вендоров DCORE(LCD)=0x28905000, GR0=0x28906000, GR1=0x28907000 (шаг +0x1000 между GR, DCORE отдельно); у нас OSD0=0x20146000, OSD1=0x20147000 (шаг +0x1000) — та же топология GR-каналов; внутренние смещения DCORE/GR-регистров из mlb_ipcu_fb.c (TRIG 0x200, OHSIZE 0x32C, IPO 0x03020100) соответствуют уже проверенным нашим 0x20146200/0x20146210 [SDK+prev report PERF §6].
4. В Linux-DTS всех вендоров **нет ни одного узла видеотракта**: кодек (H264/HEVC), JPEG/JEM, ISP/сенсор, GPU2D, I2S/AUM, JIT — отсутствуют. На M20V (HERO10) они видны только как RTOS-команды выбора клоков (HEVCC0/B0/B1/BP, JPEG, GPU2D, DIPIXELCLK0/1, AUM0-5) [SDK GoPro-Research].
5. Узлы, которых у нас в Linux нет и которые можно добавить по вендорскому образцу: I2C x3 (IRQ101-103), SPI x3 (156-158), PWM x4 (110-117), hdmac/xdmac (уже есть в mainline 6.1), timer64/IIO, exsint, misctop, NoC, IPCU (0x1c251000-наши адреса неизвестны [HYP]), usio-uart (мы уже используем UART), sdhci-ч2 UHS-II, ogma-ethernet, PCIe.
6. IPCU: mailbox-регистры 0x1c251000/0x1c252000 + shmem 0x4fe90000 (sync 0x32 байт) + буферы в DDR (GET_IPCU_BUFFER_ADDR_2GB); у GP2 evb каналы Linux<->RTOS = SPI 22/25/26/28/31/32/35/37/38/40/43/45/47/48; у GR III Linux владеет SPI 261-265. Протокол — `Documentation/devicetree/bindings/sniipcu/socionext,ipcu-device.txt` [SDK GP2].

---

## §3. Как устроено воспроизведение видео под Linux в этих изделиях

### 3.1 GoPro (GP1 HERO6/7 Black = SC2000A; GP2 HERO8-10 = karine/M20V)
- **Linux — headless-сервис**: finit+busybox, демоны gp* (gpCamApi — RPC к RTOS, gpChpIpc — «Chopes IPC», gpHttpServer — раздача файлов/превью по HTTP, gpControlD — управление, gpAth/gpNet/gpUdp — сеть, gpBleSdkD/womDaemon — BLE/wake-on-mobile). rootfs = ext4 на `/dev/nandblk` — блочном устройстве, которое физически читает RTOS и пересылает Linux по IPCU (kernel-треды `vblk_recv`, `ipcufs_recv`) [SDK HERO7 ps/dmesg].
- **Весь медиа-тракт в RTOS**: capture (SEN_*), ISP (LTM/CNR/PAS/SRO), H265/H264-encode (H265SRCN), playback (`init_playback`, AV_MOD_HANDLE_DISPLAY_LCD/HDMI/CVBS), все дисплеи (внутренний LCD по SPI st7796s, фронт-панель st7570, HDMI) [SDK rtos_tasks/rtos_boot].
- Linux никогда не трогает видеокодек: в 4.19 и karine-конфигах нет ни одного codec/fb/media-драйвера; HERO10: gpHttpServer держит 320 МБ VSZ (кэширует превью/фото, раздаёт по HTTP), но кадры ему поставляет RTOS.
- Клок-менеджмент медиаблоков — тоже RTOS (FJ_Top_Set_Clock_Select_HEVCC0/HEVCB0/HEVCB1/HEVCBP/JPEG/GPU2D/DIPIXELCLK/AUM0-5) [SDK].

### 3.2 Socionext BSP (m10v_mono EVB)
- Путь показа кадра Linux-ом: RTOS кладёт кадр в DDR и пишет mailbox IPCU → `mlb_ipcu_fb.c` читает сообщение, программирует GR-канал (GRSA-адрес, размер, IPO 0x03020100, TRIG) → дисплей. Форматы Linux-fb: RGBA8888/RGBA4444. Для видео — MAIN-слой YVYU остаётся за RTOS (disp8m-путь в EVB).
- `m10v_HDMI_UI` — статичная картинка Qt/QWS поверх fb; `m10v_multimedia_server` — RTSP-сервер H264+JPEG+YUV от RTOS.
- Т.е. даже в «эталонном» BSP Socionext видео-декодирование в Linux отсутствует — есть приём ГОТОВЫХ кадров/потоков.

### 3.3 Ricoh GR III / GR IV
- GR III: Linux 4.4.15 (Yocto Poky 2.2) — сервисы camctld/sysmgrd/netmgrd/bled/webapid/usbd/mtpd; **без fbdev** (в defconfig закомментировано), LCD рисует RTOS; Linux-fb (IPCU) включён только для HDMI GR0 (fb_gr10) с фиксированным буфером 0xA962C000 [SDK dts].
- GR IV: Linux 5.15.182 — 160 МБ, ещё меньше драйверов, fbdev выпилен; мост RTOS→Linux `lcmd` (ExecLinuxCommand → sysmgrd → popen) [SDK radium-wang].
- Все «видео»-функции (в т.ч. новый 3K-мод cqkking) — патчи RTOS-образа: LiveViewMovieSetup, MovieRecordTable, VPU MB-grid 192x108, CIS-режимы сенсора.
- Моды DOOM: рисуют в RTOS-канвас live-view (blit 32bpp через дескриптор поверхности), звук: «No sound» [SDK Nielk74 README, lemonadesaltbagel README].
- Вывод: «как GR III играет видео» — никак не через Linux: декод+вывод = RTOS; Linux-часть не участвует.

### 3.4 killsmm (публичный проект поверх BSP)
Архитектура: RTOS (кодек+ISP) → IPCU555 (mailbox + кадры в DDR) → Linux-сервер → live555 RTSP (H264 discrete framer + GPS SEI) + HTTP JPEG/YUV capture + MediaRecorder (писать файлы) + vue-панель. Управление RTOS — команды cmd_set/cmd/param (start_preview=0x0,0xb,0x2; start_record=...,0x8; set_resolution=0x1,<канал>,<enum FJ>). Это ГОТОВЫЙ образец «родной RTOS-кодек как бэкенд для Linux-приложений» [SDK].

### 3.5 HERO7 Silver (Qualcomm, для контраста)
Единственный найденный случай «видео-ядра под Linux» в экшн-камерах — APQ8053: Venus V4L2-кодек (venus@1de0000 + firmware venus + secured CMA-пулы bitstream/pixel/non_pixel), MDSS-дисплей, Android-стек. Полезно как модель организации, но к M10V непереносимо (другое железо) [SDK silver dtbdump].

---

## §4. Что готово к переносу в наше ядро 6.1 (ранжировано)

| # | Кусок | Откуда | Объём/оценка | Что делать для 6.1 |
|---|---|---|---|---|
| 1 | **IPCU-стек**: sni_ipcu_drv (449) + sni_ipcu_comm (179) + sni_ipcu_parts (618) + shared_mem + block/ipcu.c (458) + fs/ipcufs.c | [SDK] m10v_mono\linux-bsp\linux-4.4.15\drivers\sniipcu\, drivers\block\, fs\; также в GP2 4.19 и Ricoh 4.4 | ~1.7-2.5 тыс строк; 2-4 дня | 4.4→6.1: platform driver API в основном совместим; заменить on-of-address, проверить mailbox-API (не обязателен — свой протокол); наш адрес IPCU неизвестен [HYP] — найти по EG-прошивке; параметризовать каналы через DTS |
| 2 | **mlb_ipcu_fb.c** (3439) — fbdev GR/DCORE с IPCU-кадрами | [SDK] m10v_mono\...\drivers\video\fbdev\mlb_ipcu_fb.c; Ricoh GRIII_221 (3508) | 2-4 дня | fbdev API жив в 6.1 (fb_ops/fb_var_screeninfo/pan_display); убрать uapi/ipcu_userland-зависимость, если IPCU свой; подставить наши базы (0x20144000 DCORE, 0x20146000/7000 GR); сверить IFMT с нашими (у нас OSD0 YYUV IFMT=6 [CODE] — вендорские коды 0=RGBA8, 2=RGBA4444; таблицу кодов IFMT M-10V ещё собирать) |
| 3 | **disp8m-fb.c** (1310) — MAIN=YVYU + OSD0/1=ARGB, pan_display+vsync-completion | [SDK] m10v_mono\...\fbdev\socionext\disp8m-fb.c; Ricoh тот же | 1-2 дня (fdb-зависимость ~150 строк вырезать) | уже детально изучен ранее (PERF §6); для 6.1: register/framebuffer-alloc API стабильны; наш скан-аут OSD0 приёмет RGBA-вариант этого драйвера; таймеры→timer_of, завершение vsync = completion на IRQ дисплея (какой IRQ у JDS DISP — определить [HYP]) |
| 4 | **xdmac/hdmac** — уже в mainline (6.1 имеет milbeaut-xdmac/hdmac в drivers/dma) | mainline | 0 (есть) | только DTS-узел с нашими адресами; у нас в 6.1 CONFIG уже проверять [CODE] |
| 5 | i2c-milbeaut / spi-milbeaut / pwm-milbeaut / reset-milbeaut / pinctrl-milbeaut / timer64 / exsint | [SDK] GP2 4.19 (уже 4.19-стиль) | по 0.5-1 день каждый | минорные API-правки; нужно только если появится периферия на этих шинах |
| 6 | sdhci-milbeaut / milbeaut_usio | mainline | 0-0.5 дня | скорее всего уже в нашем 6.1 (наш SD работает) [CODE] |
| 7 | **Драйвер H.264 декодера** | НЕ СУЩЕСТВУЕТ | — | см. §5. Единственный путь к «аппаратному YouTube» — вариант А: IPCU+RTOS-кодек камеры (см. п.1 + изучение EG-RTOS команд, что делает агент D1 по SDK h264_decode.c); вариант Б: писать V4L2 M2M-драйвер на 0x24070000 с нуля (микропрограмма Ribery из SDK — необходима, вне этой части) |
| 8 | Аудио (I2S/AUM) | НЕ СУЩЕСТВУЕТ в Linux у вендоров | — | нет даже образца; только RTOS |

Практическая связка для цели «YouTube на камере»: наш VLC/WebKit (armel, soft-float) остаётся программным декодером; альтернатива без написания кодек-драйвера — п.1+п.2: заставить штатный RTOS камеры декодировать файл (команды типа killsmm rtos_cmd: movie_open/play из SDK fj\movie) и получать кадры IPCU-ом в Linux для отображения через mlb_ipcu_fb/disp8m. Для этого нужен протокол EG-RTOS (низкий уровень — зона D1/SDK), но транспорт и дисплей уже имеют готовые GPL-образцы.

---

## §5. Что НЕ найдено (честно)

1. Linux-драйвер H.264/H.265 декодера (и энкодера) для Milbeaut M10V — готового нет нигде; в mainline и вендорских деревьях ноль. Годные куски для самостоятельного написания: структура V4L2 M2M — стоковые примеры (vim2m, mtk-vcodec, s5p-mfc в GP2-дереве 4.19 как шаблоны), протокол IPCU, регистры DCORE. Сам блок 0x24070000 в вендорских Linux-DTS не фигурирует.
2. V4L2-драйвер JPEG (JEM) для M10V — нет (JPEG-клок только в RTOS-командах M20V).
3. ASoC/I2S-драйверы для M10V — нет ни в одном дереве; звук у GR-модов отсутствует.
4. fbdev/DRM-драйвер Milbeaut в mainline — нет (disp8m/fdb так и не апстримлены; [WEB] подтверждено поиском).
5. «YouTube/браузер под Linux на Milbeaut-камере» — примеров не найдено; gpHttpServer GoPro раздаёт медиа по HTTP, но не потребляет.
6. Адрес IPCU на кристалле Z50 (EG) — не определён в этой части (в EG-дампах не искался; [HYP] что он есть — очень высокая: IPCU есть у BSP, GoPro и Ricoh на SC2000A).
7. Деревья `tkernel`, `tron-forum_*`, `m10v_ca7_rtos` (RTOS-сторека) — сознательно не дублировал: это зона агента D1.

## Файлы
- `<workspace>\isledovania\2026-12-04-video-playback\d2-vendor-linux\REPORT-RU.md` — этот отчёт
- `<workspace>\isledovania\2026-12-04-video-playback\d2-vendor-linux\EXTRACT-m10v-dts-map.md` — полная карта периферии M10V по DTS + сверка с Z50
- `<workspace>\isledovania\2026-12-04-video-playback\d2-vendor-linux\EXTRACT-defconfigs-media.md` — медиа-опции defconfig всех вендоров

## Веб-источники [WEB]
- https://lkml.rescloud.iu.edu/hypermail/linux/kernel/1903.0/01378.html — [PATCH v4 00/10] Add basic support for Socionext Milbeaut M10V (только базовый SoC)
- https://lwn.net/Articles/629162 — Support for Fujitsu MB86S7X SoCs (LWN, предок BSP)
- https://gethypoxic.com/blogs/technical/socionext-gp1-sc2000a-study — Socionext GP1/SC2000a/M10v study (boot layout: M0 + stubby + DTB + linux)
- https://www.microcontrollertips.com/image-processing-ic-targets-drones-action-cameras — SC2000 = M10V 8-го поколения Milbeaut
- https://socionextus.com/wp-content/uploads/2017/07/SC2000__SNA-Info_high-res-.pdf — SC2000 product info
- https://android.googlesource.com/kernel/common/+/refs/tags/android13-5.15-2024-11_r10/drivers/gpio/gpio-mb86s7x.c — mb86s7x gpio в mainline

## Первоисточники

- `<workspace>` — рабочее пространство исследований [`Z:\proshivka`](https://github.com/n510z/z50-open-gate/blob/main/collection/README.ru.md) (в репозиторий не входит).
