# EXTRACT: Медиа/дисплей/аудио опции вендорских defconfig (M10V)

[English version](d2-vendor-linux-extract-defconfigs-media.md)

> Архивный документ. Первоисточник: Z:\proshivka\isledovania\2026-12-04-video-playback\d2-vendor-linux\EXTRACT-defconfigs-media.md.

Обозначения (теги оригинала приведены к латинским): [SDK] — вендорские исходники (путь + строка).

## 1. Socionext BSP `milbeaut_defconfig` 4.4.15
[SDK] <workspace>\mv10\sources\m10v_mono\linux-bsp\linux-4.4.15\arch\arm\configs\milbeaut_defconfig
- CONFIG_FB=y, FB-драйвер не выбран явно (в дереве есть FB_FDB_DISP8M/CONFIG_FB_SOCIONEXT_FDB и mlb_ipcu_fb, у продукта - по DTS sni-gr)
- CONFIG_MEDIA_SUPPORT=y - только stock (UVC/soc_camera/vivid)
- CONFIG_SNI_IPCU=y, CONFIG_IPCU_FS=y
- CONFIG_SOUND - отсутствует
- каталог drivers в ядре BSP: block clk clocksource dma i2c input mailbox mmc net pci pinctrl reset sniipcu spi tty uio usb video (drivers/media НЕТ)

## 2. GoPro GP2 `milbeaut_m10v_defconfig` 4.19.124
[SDK] <workspace>\mv10\sources\hypoxic_GP2-linux-4.19.124\arch\arm\configs\milbeaut_m10v_defconfig (строки 194-209, 347, 374)
- CONFIG_MEDIA_SUPPORT=y, MEDIA_CAMERA_SUPPORT=y, MEDIA_CONTROLLER=y, VIDEO_V4L2_SUBDEV_API=y, MEDIA_USB_SUPPORT=y, USB_VIDEO_CLASS=y (вебкамера по USB)
- V4L_PLATFORM_DRIVERS=y + SOC_CAMERA=y (legacy заглушки), V4L_MEM2MEM_DRIVERS=y + V4L_TEST_DRIVERS=y + VIDEO_VIVID=m (тестовый)
- CONFIG_FB=y БЕЗ ни одного конкретного fb-драйвера (headless)
- CONFIG_IPCU_FS=y, CONFIG_SNI_IPCU=y
- CONFIG_SOUND отсутствует
- arm64 karine (HERO10): + CONFIG_IPCU_VBLK=y; [SDK] GoPro-Research\GoPro HERO10\linux_config.txt: 1178 IPCU_VBLK, 2291 MEDIA..., 2439-2443 FB=y + FB_CFB_FILLRECT=m

## 3. Ricoh GR III `milbeaut_ricoh_defconfig` / `milbeaut_ricoh_GRIII_HM_defconfig` (4.4.15)
[SDK] <workspace>\mv10\sources\ricoh-imaging_oss\GRIII_221\linux-kernel-1.21.2\arch\arm\configs\ (206-221, 273, 350)
- CONFIG_MEDIA_SUPPORT=y (только UVC/тест), CONFIG_FB=y, но в GRIII_HM (продукт) строка `# CONFIG_FB=y` ЗАКОММЕНТИРОВАНА - фреймбуфера нет
- CONFIG_SNI_IPCU=y, CONFIG_IPCU_FS=y
- CONFIG_SOUND отсутствует

## 4. Ricoh GR IV `milbeaut_ricoh_EG1_HM_defconfig` (5.15.182)
[SDK] <workspace>\mv10\sources\ricoh-imaging_oss\GRIV_121\linux-5.15.182\arch\arm\configs\milbeaut_ricoh_EG1_HM_defconfig (302 строки всего)
- `# CONFIG_MEDIA_SUPPORT=y` - закомментировано; `# CONFIG_FB=y` - закомментировано
- CONFIG_SNI_IPCU=y, CONFIG_IPCU_FS=y
- drivers: block clk dma i2c mmc net pinctrl reset snihotplug spi tty usb - НЕТ ни video, ни sniipcu-отдельного каталога

## Общий вывод
Во всех 4 вендорских конфигурациях Linux на M10V:
- нет V4L2 mem2mem кодека, нет JPEG-драйвера, нет fb-драйвера у продуктов (кроме BSP EVB с sni-gr), нет звуковых драйверов;
- медиа = UVC-вход (webcam) в тестовых целях;
- IPCU всегда включён (fs + vblk) - это обязательный слой Linux<->RTOS.

## Первоисточники

- `<workspace>` — рабочее пространство исследований [`Z:\proshivka`](https://github.com/n510z/z50-open-gate/blob/main/collection/README.ru.md) (в репозиторий не входит).
