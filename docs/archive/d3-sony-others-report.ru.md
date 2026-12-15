# D3: Sony, Nikon новее (EXPEED 7), Hasselblad/Leica/Pentax/Sigma/Fujifilm/Olympus и прочие — как у них устроены Linux и видео

[English version](d3-sony-others-report.md)

> Архивный документ. Первоисточник: [`Z:\proshivka\isledovania\2026-12-04-video-playback\d3-sony-others\REPORT-RU.md`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/isledovania/2026-12-04-video-playback/d3-sony-others/REPORT-RU.md), 2026-12-04.


Дата: 2026-12-04. Вопрос владельца: как у Sony, GoPro и других устройств Linux работал с видео
(аппаратный видеотракт), что можно взять для нашего Linux 6.1 на Z50 (Milbeaut M-10V, 2xA7 без NEON).
Плейсхолдеры: **[CAM]** прочитано в локальном коде, **[CODE]** наш код/конфиги, **[SDK]** вендорские
исходники, **[QEMU]** эмулятор, **[WEB]** веб (все URL открыты 2026-12-04), **[HYP]** гипотеза.
Ничего не запускалось и не скачивалось; только чтение локальных деревьев и веб.

Контекст предыдущих отчётов: [`..\..\2026-12-04-Z50-H264-PLAYBACK-RU.md`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/isledovania/2026-12-04-Z50-H264-PLAYBACK-RU.md) (драйвер H.264 Z50 в EG),
[`..\..\2026-12-04-EMULATOR-SOURCES-ITOGI-RU.md`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/isledovania/2026-12-04-EMULATOR-SOURCES-ITOGI-RU.md) (модель кодера abaeyens, WonderLantern EXPEED 7).

---

## 0. Короткие ответы

1. **Единая картина у всех: Linux в камере НЕ владеет видео.** У Sony (BIONZ X/XR), Ricoh GR III/IV
   (Milbeaut SC2000/M-10V), Hasselblad X2D II (Android), Samsung NX (Tizen), Olympus (Linux-копроцессор),
   Leica M11 (RTOS + Linux-ядро в образе) — видеотракт (сенсор→ISP→кодек→дисплей) живёт в RTOS/фирменном
   сервисе, а Linux обслуживает сеть, USB, накопители и интерфейс. Ни в одном GPL-дампе нет ни драйвера
   кодека, ни драйвера дисплея для видеотракта. Готового «аппаратного декодер → дисплей» кода под Linux
   **нет ни у кого**; годные куски перечислены в §5.
2. **Самое ценное для нас — Ricoh GR III/IV (Pentax): там тот же SoC-семейство SC2000/M-10V, что у Z50,
   и Ricoh опубликовал полные GPL-исходники** Linux 4.4.15 (GR III) и Linux 5.15.182 (GR IV) с
   платформой `mach-milbeaut`, DTS `sc2000*.dtsi`, драйверами IPCU (RTOS↔Linux), IPCU-блочным
   устройством и fbdev `socionext/disp8m` — это прямые шаблоны GPL-2.0 для нашего дерева [CAM].
3. **Nikon сам публикует GPL для Z8** (`Z8_v1.00-GPL_sources.tar.xz`, [WEB]) — состав не проверен
   (скачивание запрещено); если там ядро, это первый публичный Linux-исходник EXPEED 7. Отдельно в
   Leica M11 (тот же класс SoC SC2000, «Ludwig») в прошивке лежат и RTOS, и **Linux-ядро (TOC #84)**,
   и загрузчик Stubby (TOC #80) — т.е. у части EXPEED-класса камер Linux присутствует в образе даже
   при RTOS-управлении [CAM].
4. **WonderLantern z8/z9-qemu (GPL-2.0-or-later) — готовый референс протокола Wave5** (EXPEED 7):
   регистры, FIO-рукопожатие, команда CREATE с work/ring-буферами, очередь команд глубиной 4,
   два банка по 32 кадровых буфера, завершение через IRQ и счётчик — переносится как образец
   конечного автомата «декодер → кадры → дисплей» и как паттерн «кодек на хосте в QEMU» [QEMU].
5. **Hasselblad X2D II = Android** (устройство `eagle2_hb722`, ADB, SELinux): UI камеры — QML/Qt,
   функции-MOD — C-демоны с манифестом SHA-256 под `/system/camera-mods/`, зум воспроизведения —
   локальный HTTP-сервер отдаёт регионы кадра QML-клиенту. Архитектурно поучительно, код
   Android-зависим — не переносим [CAM].
6. **Что не переносится**: Android/Qt-стек Hasselblad; RTOS-модели Panasonic/Fujifilm/Olympus/Pentax-K
   (нет Linux-видео вообще); `arcanelantern_*`, `Erlla`, `RebornTGW`, `matheusbgodoi` — это хостовые
   PTP/патч-утилиты, внутренней архитектуры камеры не раскрывают; Fenestra — CC BY-NC-SA (только идеи).

---

## 1. Sony

### 1.1. ZV-E10 (BIONZ X, CXD90014/CXD900x0) — официальный GPL-дамп

Репозиторий: `<workspace>\mv10\sources\sony-zve10-gpl-2.02\` [SDK].

- Ядро: **Linux 3.0.27 + PREEMPT_RT (-rt106)** — `src\linux-kernel\linux-kernel\Makefile:1-5`
  (VERSION=3, PATCHLEVEL=0, SUBLEVEL=27) и `localversion-rt` = `-rt106` в
  `linux-kernel.tar.gz` (полное дерево, 21 219 файлов; в `src\` лежит только дельта).
- Извлечённый `.config` (копия: `<tmp>\z50-video\d3\sony-zve10-dot-config.txt`):
  `CONFIG_PREEMPT_RT_FULL=y`, `CONFIG_SMP=y`, `CONFIG_NR_CPUS=4`, `CONFIG_HZ=100`,
  `CONFIG_ARCH_CXD900X0=y`, `# CONFIG_FB is not set`, `# CONFIG_DRM is not set`,
  `# CONFIG_MEDIA_SUPPORT is not set`. Linux-сторона **вообще не касается видео** — ни fbdev,
  ни V4L2. Включены: сеть (netfilter), USB-хост (rndis/cdc_ncm), evdev/uinput, AMBA-UART.
- Платформа: `arch/arm/mach-cxd900x0/` — CPU_V7 + GIC + PL310 (L2!), SMP, PCIe,
  ядро по адресу `0x6000_0000`, DDR0 = 1 ГиБ + DDR1 = 256 МиБ (Kconfig. Дата-офсет `0x008000`).
  Mach-cxd90014 — только Kconfig (ARCH_CXD90014BASED, CPU_V7).
- **EJ** — фирменная подсистема Sony (IOMMU-подобная адресация): `CONFIG_EJ=y`,
  `CONFIG_EJ_RCU_SONY=y`, `EJ_USE_DOMAINS`, `EJ_SIMPLE_ASID`, `EJ_MAX_CONCURRENT_255`,
  `EJ_USE_SUPERSECTION` (.config); в A7M4 — `arch/arm64/Kconfig.ej` (`EJ_USE_FPSIMD`,
  `EJ_USE_EL3`, cmdline по физ-адресу `0x400001000`) [CAM].
- **UDIF** — OSAL-каркас драйверов Sony (`drivers/udif/`: bdev/cdev/device/driver/io/irq/malloc/proc,
  Kconfig: «OS abstraction layer, for Unified Driver Module (I/F)», драйверы регистрируются
  на kernel-threads с приоритетами) — аналог нашего «сервисного» слоя, лицензия GPL-2.0 [CAM].

Вывод по ZV-E10: даже у Sony в GPL **нет** ни кодека, ни дисплея — воспроизведение/просмотр
живёт в RTOS-части. Архитектурно Linux = сервис-ОС (то же решение, что у нас).

### 1.2. A7M4 / BIONZ XR (CXD90057) — GPL + RE от DavidBuchanan314

Репозитории: `DavidBuchanan314_--_Sony-ILCE-7M4-Linux` (GPL-2.0) и
`DavidBuchanan314_--_ILCE-7M4-RE` (CC BY-SA 4.0 / разные) [SDK].

- Ядро **Linux 4.9.337, arm64**: `linux-kernel\Makefile` (VERSION=4 … SUBLEVEL=337).
- **SoC BIONZ XR = 4 x Cortex-A35 (ARMv8-A64)** — `arch/arm64/boot/dts/cxd/cxd90057.dtsi:91-126`
  (4 узла `cpu@0..3`, `compatible = "arm,cortex-a35", "arm,armv8"`, boot `spin-table`, GIC, L2).
  A35 имеет NEON/FPU — но это другая архитектура, к нашому без-NEON A7 прямо не применимо.
- Периферия в DTSI: 5x UART, 2x designware-I2C, 5x PL022-SPI, dwc3-USB, 5x PCIe (RC+EP),
  arasan-sdhci (eMMC), SCU/syscon, SPACC-крипто (`f7fc0000`). **Ни дисплея, ни кодека, ни ISP**
  — видеоцеликом вне Linux. `CONFIG_MEDIA_SUPPORT=m` в defconfig включена только ради
  **USB-вебкамеры**: `CONFIG_USB_F_UVC=m`, `USB_GADGET=y` (`arch/arm64/configs/cxd90057_set_defconfig:1797-1813`
  и блок gadget) — UVC-gadget транслирует живой кадр наружу.
- Defconfig-семейство: `cxd90057_{set,ice,ipv4,nfs}_{fpu,set}_defconfig` — 8 вариантов;
  FPGA/FVP/QEMU-варианты DTS (`fvp.dts`, `qemu.dts`) — Sony сама эмулирует своё ядро в QEMU/FVP [CAM].
- Память (по [`README.md`](README.md) ILCE-7M4-RE, из `/proc/iomem` живой камеры): System RAM `0x4_00000000`,
  ctrlreg `f7000000`, eSRAM `fe000000` (16M), BootROM `ffff0000` (таблица скремблирования ключей
  на `ffff_b800`); eMMC зашифрован **AES-XTS** без подписи; секретный UART-бутлоадер в BootROM.
- Формат разделов eMMC — SDM2: `block/partitions/sdm2_partition_table.h`
  (`SDM_LABEL_MAGIC 0x36343238`, до 30 разделов, поля start/size/type/flag) — пригоден как
  образец парсера таблицы разделов [CAM].
- `elpspacc/` — драйвер + userspace-обёртка криптоускорителя SPACC (insidespur), GPL-2.0 [CAM].

Вывод: у BIONZ XR видеотракт тоже целиком в RTOS/проприетарном процессе (у a1 II это
«camera main process» — см. 1.3). Полезные переносимые артефакты: паттерн «Linux = сервис-ОС +
UVC-gadget для вебкамеры», SDM2-парсер, CARVE-OUT через EJ/IOMMU (идея резервирования памяти
под кодек через специализированный транслятор адресов — у нас эту роль может играть
CMA/reserved-memory).

### 1.3. Прочие Sony-репозитории (a7m4/a6700/a1ii/… custom firmware, open gate)

`Erlla_--_sony-a7m4-custom-firmware`, `leogenot_*`, `matheusbgodoi_*`, `RebornTGW_--_Sony-Open-Gate-Lab`,
`arcanelantern_*`, `Hearts-Ace_*`, `Kagander_a6000-Mods`, `Itinerary200_a7m4-lut`,
`FreexFox_project-arcoiris`, `PrintStructor_*`, `Lost-week-1025_CXD90057-CST`, `Jimmy6Smiles_--_Sony-Alpha-Research`:

- Это **хостовые** инструменты: патчеры прошивок (Python, FAT/диффы), PTP/SDIO-управление по USB,
  RAM-патчи «open gate». Внутренностей видео-тракта камеры не раскрывают [CAM: README, directory structures].
- Исключение с пользой: `Jimmy6Smiles_--_Sony-Alpha-Research` описывает на α1 II цепочку
  «factory-сервис → загрузка библиотеки в основной процесс камеры → resident-расширение с
  нативным меню» — то есть у новых BIONZ XR расширяемость идёт **через инъекцию в главный
  RTOS-процесс**, не через Linux [CAM].
- Sony-эмуляторы (`bionz-x-research`, `cokeenet_zve10-qemu`, `Lincan19540_--_fx30-*`) разобраны в
  прошлом раунде ([`..\..\2026-12-04-EMULATOR-SOURCES-ITOGI-RU.md`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/isledovania/2026-12-04-EMULATOR-SOURCES-ITOGI-RU.md) §4.1): до кодека/записи никто
  не дошёл; полезен только шаблон `bionz_jpeg.c` «регистры + память гостя + кодек на хосте + IRQ».

---

## 2. Nikon новее (EXPEED 7) и эмуляторы WonderLantern

### 2.1. Есть ли GPL/Linux у Nikon EXPEED 7

- **Да, Nikon публикует GPL-исходники Z8**: страница [WEB] https://imaging.nikon.com/imaging/oss/en/download/Z8_v1.00.html
  предлагает `Z8_v1.00-GPL_sources.tar.xz` + PDF лицензий (портал: https://imaging.nikon.com/imaging/oss/en).
  Состав архива владельцу неизвестен (скачивание в этом раунде запрещено). **Рекомендация: скачать
  в следующем раунде и проверить, есть ли там ядро Linux** (аналог Leica M11 §3.2, где в образе
  лежит и RTOS, и ядро). Если да — это первый публичный EXPEED 7 Linux-исходник [WEB].
- Локальные PIPA12344/WonderLantern-репозитории Linux не содержат — все они патчи RTOS-образа [CAM].

### 2.2. Fenestra Z8 (PIPA12344_Fenestra-Z8-C311-source) — RTOS-платформа расширений

- Ядро: платформа модулей для Z8 C3.11: модули из папки `FENESTRA/` на карте, WLM-SDK,
  [`docs/architecture.md`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/isledovania/2026-11-24-socionext-lcd/a2-emulator/ext/RdWing_z8-qemu/docs/architecture.md): слои Core/Common-native/Platform-profile/Modules/Host-tools;
  **реестр привязок** (`bindings`) с ABI/версией/адресом/эталонными байтами прошивки; именованные
  сервисы (`camera.display.scene`, `camera.video.h265`); UI-объекты PAGE/ACTION/SWITCH/… через
  нативный композитор; паника/отладка по USB. Лицензия ядра **CC BY-NC-SA 4.0** (код брать
  нельзя), примеры модулей — GPL-3.0-only [CAM].
- Пример `examples/h265/module.c` — управление битрейтом H.265 через привязку `camera.video.h265`
  (т.е. видеонастройки EXPEED 7 наружу выставлены как сервисы); `examples/prores`, `log_colour`,
  `framing` — аналогично. `NikonFirmwarePatch-04.18` (та же семья): ProRes-качество, pixel shift,
  Log3G10/RWG, S-Log3, WAV-звук — всё **дата/код-патчи прошивки**, без Linux [CAM].
- Что берём: архитектуру «реестр именованных привязок + capability-биты + сервисные сообщения
  через обменник с копированием» — она хорошо ложится на наш IPC-канал Linux↔(будущий) декодер.
  Код — только как документация идей.

### 2.3. Модель видеотракта Wave5 в эмуляторах WonderLantern — главный референс

- **Декодер (Z8)**: `<workspace>\mv10\sources\WonderLantern_z8-qemu\qemu\nikon-wave5-decode.h`
  (146 строк, GPL-2.0-or-later, RdWing) — хостовый декодер на FFmpeg (`avcodec`+`av_parser`),
  **два банка по 32 слотов плоскостей** `WlVideoDecBuffer buffers[2][32]` (stride/interleaved/nv21),
  очередь команд глубиной 4 (`WL_DEC_COMMAND_DEPTH`), флаги `write_bus`, `display_flags`, POC-порядок,
  ограничение 32 МиБ на кадр [QEMU].
- **Протокол гостя (Z8)**: `nikon-z8-wave5.h` (1042 строки): база `0x16010000`; FIO-рукопожатие
  через `0x20`/`0x24` с фиксированным списком смещений (`0x88f0…0xff00`); команды: `8`=CREATE
  (work-буфер `0x114`/`0x118`, битстрим-ring `0x11C`/`0x120`, глубина очереди `0x13C`), `0x40`=SEQ,
  `0x80`, `0x100`=DECODE (результат в `0x1E0` = счётчик<<16 | результат), `0x8000`=подача потока
  (индекс записи `0x11C`), `0x20`/`0x10`=destroy; завершение — pending `0x30`, маска, биты
  инстансов `0x1E4/0x1E8/0x1FC` [QEMU].
- **Кодер (Z9/ZR)**: `WonderLantern_z9-qemu\qemu\nikon-z9-wave5.h` (714 строк) +
  `nikon-wave5-codec.h` (226 строк, x264/x265): плоскости-источники `0x148+p*4`, страйды `0x154`,
  формат `0x158`, crop `0x134/0x138`, fps `0x174/0x178`, «ко−padding», AUD-выравнивание пакетов
  (комментарий про муксер: «Omitting it lets the mux overwrite VCL bytes at +7») [QEMU].
- Значение для нас: (а) образец конечного автомата драйвера декодера с двумя банками кадров —
  **ровно та же схема «два входных буфера», что видна в драйвере Z50** (`DECEVENT_H264BUFFER0/1_EMPTY`,
  отчёт [`..\..\2026-12-04-Z50-H264-PLAYBACK-RU.md`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/isledovania/2026-12-04-Z50-H264-PLAYBACK-RU.md)); (б) приём «реальный битстрим гостя → декодер
  на хосте → готовые плоскости в ОЗУ гостя → IRQ» для проверки нашего playback-тракта в QEMU;
  (в) сами регистры Wave5 к нашему блоку `0x24070000` отношения не имеют (другое поколение).
- Сравнение с EXPEED 6-моделью abaeyens ([`..\..\2026-12-04-EMULATOR-SOURCES-ITOGI-RU.md`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/isledovania/2026-12-04-EMULATOR-SOURCES-ITOGI-RU.md) §3):
  протоколы различны (у Wave5 — FIO-рукопожатие и command-queue, у EXPEED 6 — статус/ACK `0xC28/0xC30`
  и NAL-кольца), но общий скелет «кадры по адресам из регистров + IRQ + счётчик готовых» общий.

### 2.4. SoC EXPEED 7 — что известно

- WonderLantern z9/zr-qemu моделируют платформу как **«Four AArch64 CPUs, GIC»** [CAM: README z9-qemu].
- Публичного официального описания CPU нет; в сети — teardown-слухи «Socionext, GlobalFoundries
  22FDX FD-SOI, Cortex-A78AE + Mali» [WEB, not confirmed by a primary source] → считаем **[HYP]**.
- Для нас неважно: наш код ядра — armv7 soft-float; EXPEED 7 — только референс архитектуры.

---

## 3. Hasselblad, Leica, Pentax, Sigma, Fujifilm, Olympus, DJI и прочие

### 3.1. Hasselblad X2D II 100C — Android внутри

- **Подтверждение Android**: `derrickyau9_--_Hasselblad-X2DII-ADB-Enable\README.md` — камера
  отвечает `ro.product.device=eagle2_hb722`, USB-конфиг `sys.usb.config=rndis,mass_storage,bulk,acm,adb`,
  ключи ADB пишутся в `/blackbox/system/adb/misc/adb/adb_keys`; включение ADB через заводской
  диагностический канал (протокол WeiCheng97). «eagle» — Qualcomm-платформа [CAM+WEB, HYP on the SoC vendor].
- **UI камеры — QML/Qt**: `Jimmy6Smiles_--_Hasselblad-X2DII-400MP-Source\firmware\pixel-shift\1.2.2\ui\*.qml`
  (PixelShiftModeController.qml и др.) — интерфейс функций собран на QML поверх нативного UI [CAM].
- **MOD-архитектура**: `shared\backend-start.sh` (`#!/system/bin/sh`, SELinux `chcon u:object_r:sel_device:s0`,
  манифест sha256sum -c, RAM-каталоги `/dev/x2d2-*-v1/{jobs,cache,scratch}`, проверка
  `pidof camera-service` и `grep capture-plugin.so /proc/$PID/maps`) + `backend_entry.c` —
  функции регистрируются в заводской `camera-service`, не владеют startup-файлами [CAM].
- **Воспроизведение/зум**: `src\zoom\zoom_server.c` — локальный loopback-HTTP-сервер
  (`GET /region/x/y/w/h`, ответ image/x-portable-pixmap, порт 38407, TTL, строгие проверки),
  QML-клиент запрашивает регионы 400-Мп кадра; `src\native-codec\nv16_window_read.h` — чтение
  тайла из NV16 (4:2:2) с edge-replication по чётным координатам [CAM].
- **X1D/X2D (старые)**: прошивка `.cim` = AES-128 ECB, ключ в SoC — софт-атаки нет
  (`Konamill-bot_--_x2d-cim-notes`, «Negative result»); диффы прошивок —
  `scanfsec_--_cim-diffs-public` [CAM].
- Переносимость: сам Android/Qt — нет. Переносимые **паттерны**: (а) «тяжёлая работа — resident-демон,
  UI — тонкий клиент»; (б) HTTP-регион-сервер на loopback для зума/панорамы больших кадров —
  дёшево ложится на наш Xvfb/VLC-стек; (в) манифест-файлы + RAM-каталоги для расширений.

### 3.2. Leica M10/M11 — Milbeaut SC2000-класса + ядро Linux в прошивке

- **M11** (`matnetik_m11-firmware-notes`, MIT tools / CC docs): распакованный образ = 89 файлов;
  `docs\updater-internals.md:8-16`: **TOC #80 — загрузчик Stubby (Socionext)**; **TOC #84 — Linux kernel
  (загружается Stubby)**; **TOC #86 — main RTOS ~30 МиБ**, SoC — **Socionext Milbeaut
  «SC2000-class» (codename Ludwig)**; TOC #88 — romfs UI-активов. Апдейтер живёт внутри RTOS,
  независимого recovery нет; IMGP-апдейты (таблицы цвета) безопасны, CUST переписывает RTOS [CAM].
- Значение: **вторая после Ricoh проверка, что на SC2000-классе соседствуют RTOS (камера) и
  Linux-ядро (сервисы)**; Leica ядро не публикует (для Linux-части GPL-обязательств у Leica
  отдельная страница OSS — не проверено в этом раунде) [HYP].
- **M10** (`Issue421_leica-m10-toolkit`): хостовый toolkit (XPan/ASC/фильмы/тач), ASC отдаёт
  «hardware consumption plans», native-часть закрыта; внутренней OS-архитектуры не раскрывает [CAM].

### 3.3. Pentax/Ricoh — **самое важное: официальные GPL-исходники GR III и GR IV**

Репозиторий `<workspace>\mv10\sources\ricoh-imaging_oss\` (GPL-2.0) [SDK]:

**GR III (firmware 2.21) = Linux 4.4.15** (`GRIII_221\linux-kernel-1.21.2\`):
- Платформа **`arch/arm/mach-milbeaut/`**: Kconfig — `ARCH_M8M` (MB86S27a/M-8M) и `ARCH_MLB01`
  («Milbeaut SC2000/MLB01 platform», ARM_ARCH_TIMER) + `milbeaut_evb.c`, `platsmp.c`,
  `pm_domains.c`, `snapshot.c`; DTS **`arch/arm/boot/dts/sc2000.dtsi`** (1109 строк,
  `compatible = "milbeaut,sc2000a"`, GIC, таймеры, pinctrl mlb01/cm0, 8x USIO-UART, eSDHCI 3.0/4.0,
  eMMC 5.0, 2x mb86s7x_hdmac, **2x `socionext,ipcu-device`**, sni-spi, PWM, cdns-NAND, ogma-Ethernet,
  USB3-dwc3 (`socionext,usb3mlb01`), EHCI/OHCI, USB2-device, PCIe) — это **родное описание
  нашей SoC-семейки** [SDK].
- **RTOS-мост**: `drivers\mailbox\snrtos_ipcu.c` (mailbox_client → SN RTOS, rx/tx с
  completion), `drivers\mailbox\f_ipcu.c`, `ipcu_client.c`, `drivers\sniipcu\` (comm/drv/parts),
  **`drivers\block\ipcu.c`** — блочное устройство поверх IPCU (Linaro 2016, Jassi Brar; разделяемая
  память `SHM_OFFSET_SIZE 0x8000`, uapi `sni_ipcu_parts.h`/`ipcu_userland.h`/`shared_mem.h`) [SDK].
- **Дисплей**: `drivers\video\fbdev\socionext\` — `fdb.c` (479, каркас FDB: parent-устройство,
  которое «могут усыновлять» fdb-drm/fb-дети), `disp8m-fb.c` (1310, fbdev «DISP 2D Graphics Unit»,
  DT-атрибут `simple` → регистрация обычного fbdev), `disp8m-dpi.c` (223, DPI-панель), `f_hdmi_tx14.c`
  (1367, HDMI 1.4 head для MB86S70) — Linaro/Socionext 2013-2015, поколение M-8M (предок дисплея
  M-10V) [SDK].
- Defconfigs: `milbeaut_defconfig` (EVB) включает **`CONFIG_MEDIA_SUPPORT=y`,
  V4L_PLATFORM/M2M_DRIVERS=y, `CONFIG_VIDEO_VIVID=m`, `CONFIG_DRM=y`, `CONFIG_DRM_SOCIONEXT_FDB=y`,
  `CONFIG_FB=y`, `CONFIG_FB_SOCIONEXT_FDB=y`, `CONFIG_FB_FDB_DISP8M=y`** — доказательство, что на
  этом чипе в Linux существовал полный display/V4L2-стек (EVB-конфиг, не продуктовый);
  продуктовые `milbeaut_ricoh_*` (7 шт.: BB/HM/PP_uartoff/r03010) — FB=y, но media только vivid [SDK].
  Замечание: сами исходники DRM-FDB в GPL-дампе отсутствуют (`drivers/gpu` нет) — дельта-релиз.
- **Загрузчик**: `GRIII_221\stubby-1.21.2\` — полный GPL-исходник **Socionext Stubby**
  (mb8ac0300/mb86s7x): загрузка Linux+DTB+initramfs с vfat/ext2/romfs, RSA/SHA1/SHA256-подписи,
  <36 КиБ. Это тот же Stubby, что в Leica M11 (TOC #80) [SDK].
- Система (из `gr3x-fw-hack\docs\system.md` [CODE]): GR III = **Poky 2.2 (Yocto)** на Linux 4.4,
  демоны `camctld` (camera controller), `sysmgrd`, `netmgrd`, `bled`, `webapid` (CrowCpp), `usbd`,
  `mtpd`; библиотеки `libcmfwk.so` (IPCU+mmap+shmem), `libshmem_manager.so`,
  `libcamera-controller.so`. Docker-прогон их системы упирается в «shared memory (hardware access)
  and IPC are not working» — камера-часть через IPCU [CAM].

**GR IV (firmware 1.21) = Linux 5.15.182 на M-10V** (`GRIV_121\linux-5.15.182\`) — **тот же класс
SoC, что Z50**:
- `arch/arm/boot/dts/milbeaut-m10v.dtsi` (95 строк): **4 x Cortex-A7**, `socionext,sc2000a`,
  milbeaut-timer/usio-uart/mmio-sram+smp-sram; `sc2000.dtsi` (1111 строк, m10v-pinctrl,
  m10v-sdhci 3.0/4.0, emmc 5.0, hdmac, **ipcu-device**, sni-spi, PWM, hpnfc, ogma, USB3 dwc3,
  USB2, PCIe, sc2000a-i2c); **`sc2000-ricoh.dtsi`**: `snrtos0@0` reg `<0x1c251000 0x1000>,
  <0x4fe90000 0x32>`, `snrtos1@0` reg `<0x1c252000 0x1000>, <0x4fe90020 0x32>` — IPCU-каналы
  к SN RTOS [SDK].
- Драйверы: `drivers\block\ipcu.c` (470 строк, тот же Linaro-код), `drivers\snihotplug`
  (SN hotplug — управление сопроцессорами/доменами), clk/dma/net/pinctrl/reset [SDK].
- `arch/arm/configs/milbeaut_ricoh_EG1_HM_defconfig` — **имя «EG1» совпадает с нашей платформой EG**
  (Z50 = EG C 2.60); конфиг: SMP, BLK_DEV_RAM, **`CONFIG_IPCU_FS=y`**, без MEDIA/DRM/FB —
  Linux GR IV = сервис-ОС (карта, MTP, сеть), видео в RTOS [SDK].
- Также `hypoxic_gopro-HERO7` / `hypoxic_GP2-linux-4.19.124` (GoPro = D2) — там те же имена блоков
  SEN/SRO/B2B/STAT/PAS; не дублирую.

Вывод по Pentax/Ricoh: **лучший переносимый GPL-материал для Z50** (детали в §5). Важно: и у
Ricoh видеотракт (сенсор→ISP→кодек→LCD) в RTOS — в DTS нет ни дисплея, ни кодека; Linux GR III
крутит Yocto-приложения и сеть.

### 3.4. Sigma fp — Ambarella, RAM-моды

`lachgil_sigma-fp-lab`: RAM-моды с карты (меню RIGHT/UP), режимы M130/Open Gate/FHD120 —
патчинг сенсорных режимов; **SoC Ambarella** → внутри Ambarella-платформы обычно embedded Linux
[WEB], но репозиторий Linux-внутренностей не раскрывает; `gueipul_*` — LUT-косметика [CAM+WEB].
Для нас — только подтверждение «open gate = сенсорный режим + патч меню», без кода.

### 3.5. Fujifilm — RTOS, без Linux

`fujihack_fujihack` (GPL-3.0): C-заголовки RTOS-API (`src\ff_task.h`, `ff_screen.h`, `ff_io.h`,
`ff_ptp.h`), патчи через USB, PTP-сервер, лимит записи. Камеры X — RTOS (без Linux); `ff_screen.h`
— рисование в RTOS-фреймбуфер [CAM]. Ничего для Linux-тракта.

### 3.6. Olympus / OM System — RTOS MN103 + ARM-копроцессор с Linux

`nsud-dev_olympus-firmware-notes` (MIT tools, CC docs) — лучшая открытая документация «двух-ОС»
камеры [CAM]:

- **TruePic VIII = MN103-ядра (управление) + image engine (job-программы) + ARM-копроцессор**
  (`docs\overview.md:38-41`, `docs\bodies\comparison-technical.md:22`):
  E-M5 III / E-M1 III / OM-5 — **Cortex-A9 NEON + Linux 4.4 (36 МиБ RAM, остальная память через
  медленное uncached-окно)**; OM-5 II — Linux 5.10; **OM-1 / OM-1 II — 2 x Cortex-A53 + ARM
  Trusted Firmware + Linux 4.14**; PEN-F/E-M5 II — ARM нет.
- Роль Linux: **только Wi-Fi/BLE + одна математика** (`hhhr` — матрицы High Res Shot: запрос
  48 байт → ответ 112 байт за <100 мс). Программы: `sccore` (супервизор+root-shell), `isc_olnet`,
  `remocon`, `isc_cgi/isc_file`, `blebridge/bsa_server`. Root-shell встроен (`:ccr`),
  ARM можно грузить с SD-карты (`arm load4`) [CAM].
- **Mailbox ISC**: 48 каналов + 128 КиБ разделяемой памяти — функциональный аналог нашего IPCU [CAM].
- **Дисплей** (`docs\hardware\display.md`): контроллер VSC `0x9C000000`, 0x4000 на канал
  (ch0 = TFT/EVF, ch1 = HDMI); адреса плоскостей live-view: Y → `+0x38`, C → `+0x3C`
  (`display_vscdrv_update_set_through_addr` 0x60194e50); **гистограмма/зебра/пикинг — аппаратные**
  (HIST1-3 `+0x244..+0x24C`, HILIGHT `+0x250..+0x25C`); RAM-указатель текущего кадра `0xa26538c4+ch*0xe28`.
  Вывод их же исследователей: «полные кадры — работа image engine; ARM годится для малого данных
  и сети» [CAM].
- Для нас: (а) валидация архитектуры «кадры не через Linux»; (б) структура их display-дока
  (регистры + имена функций + событийные имена) — образец того, как стоит оформить наш будущий
  документ по GR-слою/OSD0; (в) идея «хэви-математика на Linux-копроцессоре через mailbox».

### 3.7. Canon, DJI, прочее

- Canon — в деревьях только `ottokiksmaler` NX (Samsung) и чужие; Canon EOS-эмулятор разобран
  ранее (кодека нет). DJI/Osmo — в деревьях нет (GoPro = D2). Sony-аудит см. §1.3.
- **Samsung NX1/NX500** (`ottokiksmaler_nx500_nx1_modding`) — **«full blown Linux distribution
  (Tizen) with shell, X, networking stack»**: X11 на камере, telnet/FTP/gdb, сценарии с SD,
  моды битрейта/разрешения видео, DEVMODE-команды DFMS/ST [CAM]. Ближайший существовавший коммерческий
  аналог нашего «Linux + X на камере»; их видеомоды — конфиг-патчи (битрейт/лимиты), а не драйверы.
- **Phase One IQ4** — Linux-камера («Infinite Platform»), исходники публиковались [W:
  getdpi-тред]. В деревьях отсутствует.

---

## 4. Open camera framework и общие архитектуры

- `iampaulc_open-camera-firmware` — контейнер-тулкит (не рантайм): Lumix/Leica `UPD`
  (encMode 1 = MT19937-XOR, 2 = AES-128-CBC известный ключ, 3 = 5-round AES + ECDSA P-256),
  Fujifilm `.DAT` (Type 3-8, Method-4 LZSS), Nikon `.bin` (XOR + `nkpack`); подтверждённые
  модели — старые Lumix (Venus Engine MN103S), т.е. без Linux; GH6/GH7/S5II (Linux-поколение
  Lumix) **не покрыты** [CAM].
- Сводка общих архитектур по всем разобранным камерам:
  1. **Двух-ОС «RTOS держит пиксели, Linux держит сервисы»** — Sony, Ricoh, Leica M11,
     Olympus, (GoPro — D2). Обмен через mailbox/IPCU + разделяемая память.
  2. **«Linux-камера» (UI целиком в Linux)** — GR III (Yocto+camctld), NX (Tizen+X11),
     X2D II (Android+QML+camera-service), Phase One IQ4. Видеотракт всё равно — фирменный
     демон/RTOS-сторона; Linux рисует UI и командует.
  3. **Расширения**: (а) патч образа (NikonFirmwarePatch, E4_HQ_VID, Aristyo2006 Z50);
     (б) модули с карты (Fenestra WLM, WonderLantern Z6-«cores», Sigma fp RAM-моды);
     (в) инъекция в сервис (Sony α1 II, Hasselblad capture-plugin.so);
     (г) контейнер-манифест + RAM-каталоги + sha256 (Hasselblad) — самая зрелая схема.
  4. **Кодек**: везде проприетарный; в эмуляторах заменяется кодеком хоста (WonderLantern
     x264/x265/FFmpeg, ma1co JPEG, OpenIPC/qemu-bench). Драйверный интерфейс всегда
     «двухбаночные кадровые буферы + очередь команд + IRQ + счётчик готовых» (Z50 DECEVENT_*,
     Wave5 buffers[2][32], M10V h264_decode.c).

---

## 5. Синтез: что переносится в наш Linux 6.1 на M-10V (ранжировано)

Ограничения нашего тракта: 2 x A7 без NEON, soft-float, CONFIG_MEDIA_SUPPORT/DRM выключены,
UI = Go+Xvfb→YYUV в OSD0 (GR-слой), VLC — программно, декодер в EG (RTOS-сторона,
[`..\..\2026-12-04-Z50-H264-PLAYBACK-RU.md`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/isledovania/2026-12-04-Z50-H264-PLAYBACK-RU.md)).

**Топ-3 переносимых куска:**

1. **Ricoh GR IV / GR III IPCU-стек (GPL-2.0, Socionext/Linaro)** — референс «Linux ↔ SN RTOS»
   на нашем же SoC-классе:
   - `<workspace>\mv10\sources\ricoh-imaging_oss\GRIV_121\linux-5.15.182\drivers\block\ipcu.c`
     (470 строк; блочное устройство поверх IPCU, разделяемая память, uapi-заголовки) и
     `...\GRIII_221\linux-kernel-1.21.2\drivers\mailbox\snrtos_ipcu.c`, `f_ipcu.c`,
     `ipcu_client.c`, `drivers\sniipcu\` — готовые паттерны канала «Linux просит RTOS/кодек».
     Прямо применимо к нашей задаче «Linux командует EG-декодером»: если Z50 изнутри EG
     предоставит IPCU-подобный сервис, это готовый шейп кода (лицензия GPL-2.0 = совместима).
   - Адреса наши другие (у GR IV ipcu `0x1C251000`, у Z50 периферия `0x20-0x24xxxxxx`) — код
     адрес-независим (все базы из DT).
2. **`drivers\video\fbdev\socionext\` (GPL-2.0, Linaro/Socionext)** — `fdb.c` + `disp8m-fb.c` +
   `disp8m-dpi.c`: каркас «FDB-parent + усыновлённые дети», fbdev с DT-флагом `simple`,
   DPI-панель. Шаблон для замены нашего кастомного скан-аута YYUV на честный fbdev/DRM-плоскость
   в Linux 6.1 (поколение M-8M, поэтому — шаблон структуры, не Drop-in; DISP M-10V отличается).
3. **WonderLantern Wave5-модели (GPL-2.0-or-later)** —
   `WonderLantern_z8-qemu\qemu\nikon-wave5-decode.h` + `nikon-z8-wave5.h`: конечный автомат
   декодера (CREATE/FEED/DECODE/DESTROY, очередь 4, банки 2x32, IRQ/счётчик) и паттерн «декодер
   на хосте» для нашего QEMU — использовать как скелет `z50-h264-decode.h` (наш протокол `0x2407xxxx`
   из abaeyens-модели и декомпиляции) и как приёмку «декодируй в эмуляторе, проверь кадры» [QEMU].

**Дальше по убыванию:**

4. **DTS `sc2000*.dtsi` (GPL-2.0)** GR III/IV — эталонные узлы mlb01-клоков, USIO-UART, eSDHCI/eMMC,
   HDMA, IPCU, dwc3 для чистки нашего DTS в Linux 6.1 (`<workspace>\линукс\` — только сверка имён
   совместимостей; `[S]`). Напрямую: `socionext,mlb01-*` клоки и `socionext,m8m-usio-uart` уже
   в mainline; наша выгода — согласовать имена узлов/фантомные тактирования.
5. **Sony A7M4: UVC-gadget-стек (GPL-2.0)** — `CONFIG_USB_F_UVC=m` + dwc3 в defconfig
   `cxd90057_set_defconfig` и `arch/arm64/boot/dts/cxd/usb_*.dtsi`: если захотим «Z50 как
   USB-вебкамеру» из Linux — готовый референс конфигурации (у нас A7 arm64 vs наш armv7, но
   gadget-стек архитектурно одинаков).
6. **Hasselblad zoom-сервер (MIT? — в репозитории `LICENSES/`, сам код без явных SPDX; паттерн —
   свободный)** — loopback-HTTP «region → PPM» для зума по большим кадрам: простой перенос на
   наш плеер (VLC/Xvfb), `< 300 строк` на C в `src\zoom\zoom_server.c` [CAM].
7. **Документация nsud-dev Olympus (MIT/CC)** — как оформить наш будущий «display/OSD»-документ
   и как разложить «кадр → Y/C-плоскости → регистры дисплея → RAM-указатель»; идейно —
   наш OSD0/GR-слой устроен так же [CAM].
8. **Загрузчик Stubby (GPL)** `GRIII_221\stubby-1.21.2\` — референс, как SoC-семейство грузит
   Linux+DTB+initramfs с карты/flash с подписями; полезен при изменении нашего boot-пути
   (осторожно: на Z50 бут-цепочку ведёт Nikon EG).
9. **RT-ядро Sony ZV-E10 (GPL-2.0)** — пример CONFIG_PREEMPT_RT_FULL на 4xA7/V7 с HZ=100: если
   встанет вопрос джиттера плеера, у нас есть рабочий образец RT-конфигурации той же v7-архитектуры
   (`<tmp>\z50-video\d3\sony-zve10-dot-config.txt`).

**Не переносится (и почему):**
- Hasselblad Android/QML/SELinux-стек — зависимости Android (`/system/camera-mods`, `camera-service`).
- Fenestra/WLM (CC BY-NC-SA 4.0) — некоммерческая лицензия; только идеи.
- RTOS-API Fujifilm (fujihack), MN103 Olympus, Venus MN103S Lumix — другие CPU/RTOS, Linux там
  видео не касается.
- Драйверы дисплея/кодека из GR III — поколение M-8M (MB86S27/70): регистры DISP8M не совпадают
  с M-10V-дисплеем; переносить только структурно.
- Wave5-регистры EXPEED 7 — другой кодек; наш блок `0x24070000` протокольно иной.
- Samsung NX Tizen — образ закрыт, дистрибутив не распространяется; только факт «X11 на камере
  был успешен коммерчески».
- `arcanelantern_*`/`Erlla`/`RebornTGW`/`matheusbgodoi`/`Hearts-Ace` — хостовые утилиты; внутри
  камеры Linux-части не раскрывают.

**Связь с D2 (только упоминание):** архитектура «RTOS→IPCU→Linux» у GoPro и IPCU-потоки
`m10v_multimedia_server` — та же линия, что GR IV `snrtos*@0` + `drivers/block/ipcu.c`; Ricoh-код
— недостающее GPL-звено этой линии на нашем SoC.

---

## 6. Чего не найдено (честно, с перечнем проверенного)

1. **Готового Linux-драйвера аппаратного H.264/HEVC-декодера для EXPEED/Milbeaut/BIONZ нет**
   ни в одном локальном дереве, ни в сети (в пределах этого раунда). Проверено: ZV-E10 .config
   (MEDIA/FB/DRM выключены), A7M4 DTSI/defconfig (нет display/codec-узлов; media = UVC-gadget),
   GR III/IV DTSI + defconfigs (нет display/codec-узлов), Fenestra/Z8 (настройки через RTOS-сервисы),
   WonderLantern (модели хостового кодека, не драйверы).
2. **Содержимое `Z8_v1.00-GPL_sources.tar.xz` неизвестно** — скачивание запрещено; проверена
   только страница [WEB]. Если там ядро — перепроверить §0.3 в следующем раунде.
3. **EXPEED 7 CPU-модель публично не подтверждена** — только «4 x AArch64» у WonderLantern [QEMU]
   и teardown-слухи A78AE [WEB/HYP].
4. **GoPro/DJI** — не моя часть (D2); из непересекающегося: DJI-деревьев в sources нет вообще.
5. **Panasonic нового поколения (GH6/GH7/S5II, Linux)** — в деревьях отсутствуют; `iampaulc`
   покрывает только MN103S-поколение.
6. **Плейсхолдер-репозитории**: `LuoStickmin_FAILED_RESEARCHING` (само имя — отрицательный
   результат), `aiaadikari-glitch_coolpix-p600-re`, `daqwankoenig_nikon-p510-research`,
   `huwanduf_P7000-*` — Coolpix-поколение без Linux; не вскрывал глубже (низкий приоритет,
   протоколы RTOS-эпохи).
7. **Кодек в playback-тракте GR III** — как именно Yocto-camctld проигрывает видео (GR III
   умеет проигрывать свои AVI/MP4), не раскрыто: Linux-часть имеет только webapid/mtpd-файл-сервисы;
   вероятно рендеринг в RTOS [HYP]. Точка будущей проверки через gr3x-fw-hack docker-моки.

---

## 7. Файлы и ссылки

### Локальные ключевые файлы (все пути абсолютные)
- Sony ZV-E10 GPL: `<workspace>\mv10\sources\sony-zve10-gpl-2.02\linux-kernel.tar.gz`
  (полное дерево), `...\src\linux-kernel\linux-kernel\Makefile`, `...\arch\arm\mach-cxd900x0\`,
  `...\drivers\udif\`; извлечённый .config: `<tmp>\z50-video\d3\sony-zve10-dot-config.txt`
- Sony A7M4 GPL: `<workspace>\mv10\sources\DavidBuchanan314_--_Sony-ILCE-7M4-Linux\linux-kernel\`
  (`Makefile`, `arch\arm64\boot\dts\cxd\cxd90057.dtsi`, `arch\arm64\configs\cxd90057_*_defconfig`,
  `block\partitions\sdm2_partition_table.h`, `arch\arm64\Kconfig.ej`), `elpspacc\`
- Sony A7M4 RE: `<workspace>\mv10\sources\DavidBuchanan314_--_ILCE-7M4-RE\README.md`
- Fenestra Z8: `<workspace>\mv10\sources\PIPA12344_Fenestra-Z8-C311-source\docs\architecture.md`,
  `examples\h265\module.c`
- NikonFirmwarePatch: `<workspace>\mv10\sources\PIPA12344_NikonFirmwarePatch-04.18\README.md`
- Wave5 модели: `<workspace>\mv10\sources\WonderLantern_z8-qemu\qemu\nikon-wave5-decode.h`,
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
- GR III система: `<workspace>\mv10\sources\gr3x-fw-hack\docs\system.md`
- Olympus: `<workspace>\mv10\sources\nsud-dev_olympus-firmware-notes\docs\overview.md`,
  `docs\hardware\arm-coprocessor.md`, `docs\hardware\display.md`
- Samsung NX: `<workspace>\mv10\sources\ottokiksmaler_nx500_nx1_modding\README.md`
- Fujifilm: `<workspace>\mv10\sources\fujihack_fujihack\src\ff_task.h` и др.
- Sigma: `<workspace>\mv10\sources\lachgil_sigma-fp-lab\README.md`
- Тулкит контейнеров: `<workspace>\mv10\sources\iampaulc_open-camera-firmware\README.md`

### Веб (все открыты 2026-12-04)
- Sony GPL-портал: https://www.sony.net/products/Linux
- Nikon OSS-портал: https://imaging.nikon.com/imaging/oss/en ; Z8: https://imaging.nikon.com/imaging/oss/en/download/Z8_v1.00.html
- Mainline-патчи Milbeaut M10V/SC2000: https://lkml.iu.edu/1902.2/02222.html ,
  https://lkml.rescloud.iu.edu/hypermail/linux/kernel/1903.0/01378.html
- Socionext SC2000 (PDF): https://socionextus.com/wp-content/uploads/2017/07/SC2000__SNA-Info_high-res-.pdf
- GR III(X) research: https://hackaday.io/project/191721-ricoh-griiix-firmware-exploration-and-hacking ;
  https://github.com/hhornbacher/gr3x-fw-hack ; тред DPReview (Poky 2.2):
  https://www.dpreview.com/forums/threads/ricoh-gr3-x-firmware-reversing-hacking-effort.4717276
- Sigma fp: https://camerafirmwarehacks.com/sigma ; (Ambarella — тред EOSHD/fpSup, в источнике
  утверждается, прямыми уликами не подтверждено — [HYP])
- Phase One IQ4 Linux (обсуждение GPL-исходников): https://www.getdpi.com/forum/index.php?threads/phase-one-iq4-linux-source-code.73315/page-2
- Samsung NX (первоисточники из локального README): https://www.dpreview.com/forums/thread/3964253
- (Контекст из прошлого раунда: модели кодера EXPEED 6/7 — см. [`..\..\2026-12-04-EMULATOR-SOURCES-ITOGI-RU.md`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/isledovania/2026-12-04-EMULATOR-SOURCES-ITOGI-RU.md) §9.)

## Первоисточники

- `<workspace>` — рабочее пространство исследований [`Z:\proshivka`](https://github.com/n510z/z50-open-gate/blob/main/collection/README.ru.md) (в репозиторий не входит); `<tmp>` — временный каталог рабочей станции `C:\tmp`.
