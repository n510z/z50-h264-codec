# Поиск драйвера кодека в открытых исходниках

[English version](vendor-survey.md)

Дата фактов: 2026-12-04 (под-исследования D2 и D3 серии video-playback; локальные GPL-деревья +
веб).
Пометки: [SDK] — вендорские исходники (путь); [W] — веб-источники; [HYP] — гипотеза; [EST] — оценка.

## 1. Главный вывод

В проверенных на 4 декабря конфигурациях и исходниках GoPro, Ricoh, Socionext, Sony и mainline не нашли готового Linux-драйвера аппаратного видеокодека Milbeaut SC2000/M-10V. Обзор ограничен перечисленными версиями.

## 2. Кто как устроен

| Кто | ОС/ядро | Кто ведёт видео | Что взять |
|---|---|---|---|
| **GoPro** GP1 HERO6/7 Black, GP2 HERO8-10 (тот же SC2000A/M20V) | Linux 4.4/4.19 без экрана, сервисы `gp*` | RTOS: захват, ISP, кодирование, воспроизведение, дисплеи, клоки медиаблоков. Linux получает готовые кадры/файлы по IPCU (rootfs — блочное устройство, читаемое RTOS) | Ничего готового; мост IPCU нам не нужен |
| **Ricoh GR III / GR IV** (тот же SC2000A, полные GPL) | Linux 4.4.15 / 5.15.182 | RTOS; в продуктовых defconfig `CONFIG_FB` и `CONFIG_MEDIA_SUPPORT` закомментированы (GRIII_HM:197,212); Linux-fb — только HDMI | `drivers/video/fbdev/socionext/disp8m-fb.c` (1310 строк, GPL-2.0): MAIN=YVYU, OSD=ARGB8888, pan_display+vsync — шаблон; IPCU-стек `drivers/sniipcu/`, `drivers/block/ipcu.c` |
| **Socionext BSP** (M-10V EVB) | Linux 4.4.15 | RTOS; Linux рестримит H.264 от RTOS по IPCU (live555 RTSP, `m10v_multimedia_server`) | Образец «RTOS-кодек как сервер» — не наш случай |
| **Sony** ZV-E10 / A7M4 (BIONZ) | Linux 3.0.27-rt / 4.9.337 arm64 | RTOS; `.config`/DTSI без fb, V4L2, кодека; медиа A7M4 — только ради USB-вебкамеры (`USB_F_UVC=m`) | Схема «Linux = сервис-ОС + UVC-gadget»; UDIF-каркас драйверов |
| **Nikon Z8+** (EXPEED 7) | Nikon публикует GPL `Z8_v1.00-GPL_sources.tar.xz` (состав не проверен — не скачивали) | RTOS; в эмуляторах WonderLantern кодек Wave5 смоделирован на хосте | Модель автомата декодера `nikon-wave5-decode.h` (GPL-2.0-or-later); регистры Wave5 к нам не относятся |
| **Leica M11** (SC2000-класс, «Ludwig») | В прошивке: RTOS (~30 МиБ, TOC #86) + **Linux-ядро (TOC #84)** + Stubby (TOC #80) | RTOS | Подтверждение, что Linux-ядро в образах этого класса бывает |
| **Hasselblad X2D II** | Android + ADB | Фирменный сервис камеры | Не переносится |
| Olympus (TruePic VIII) | RTOS MN103 + ARM-копроцессор с Linux (Wi-Fi + математика) | image engine / RTOS | Валидация архитектуры «кадры не через Linux» |
| Fujifilm, Pentax K, Sigma, DJI | RTOS / Linux-копроцессор Wi-Fi | image engine / RTOS | Ничего готового |

Кросс-проверка маркеров: в образе Z50 нет ни одного маркера стека Wave5/HEVC
(`INIT_VPU`, `vdi_allocate_dma_memory`, `HevcSem0`, `ENC_SET_PARAM`…), который обильно
присутствует в Z8/Z9 — инструмент сверки
[`compare_codec_markers.py`](https://github.com/n510z/z50-firmware-re/blob/main/tools/container/compare_codec_markers.py)
(каноническая копия в репозитории z50-firmware-re; таблица результата —
[`codec-marker-comparison.json`](https://github.com/n510z/z50-firmware-re/blob/main/tools/container/codec-marker-comparison.json)).
В Z50 есть `H264EV1` — наш блок 0x24070000.

## 3. Три вывода

1. **Схема «RTOS декодирует, Linux показывает» для Z50 не подходит.** У GoPro/Ricoh RTOS и
   Linux работают на разных ядрах одновременно; у нас Linux заменяет штатную прошивку на тех
   же двух ядрах — остаётся собственный драйвер.
2. **Адреса в чужих деревьях устройств не совпадают с нашими** (GIC 0x1d001000 против нашего
   0x04301000, SD 0x1b000000 против 0x2A100000, DISP 0x28905000 против 0x20144000). Их можно
   использовать только как структурную карту. Относительный layout дисплея (DCORE → GR0 →
   GR1, шаг +0x1000) совпадает с нашим.
3. **Годные куски для собственного драйвера**: протокол из SDK (`h264_decode.c`,
   `h264_ribery.c`), структуры V4L2-драйверов mainline (coda, rcar-vpu, hantro), VB2 +
   `vb2_dma_contig`, fbdev-шаблон `disp8m-fb.c`, IPCU-паттерны — всё GPL-совместимое.

## 4. Поправки к прошлым выводам (честность)

- Поправка к прошлой серии по производительности CPU: «Ricoh GR III рисует UI через disp8m-fb» — преувеличение; драйвер
  есть, но в продуктовых конфигах FB/MEDIA закомментированы. Шаблон годный, «так делают в
  продукте» — нет.
- GoPro GP2: в `milbeaut_m10v_defconfig` медиа включены (MEDIA_SUPPORT=y, VIVID=m —
  виртуальный тестовый драйвер, IPCU_FS=y), но аппаратного кодека там нет.
- IPCU-драйверы есть в 4.4.15 деревьях (BSP, GR III); в GR IV 5.15 каталога `sniipcu` нет.
