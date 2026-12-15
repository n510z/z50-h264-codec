# EXTRACT: The media/display/audio options of the vendor defconfigs (M10V)

[Русская версия](d2-vendor-linux-extract-defconfigs-media.ru.md)

> Archival document. Original: Z:\proshivka\isledovania\2026-12-04-video-playback\d2-vendor-linux\EXTRACT-defconfigs-media.md.

Tags (the tags of the original are given in Latin form): [SDK] — vendor sources (path + line).

## 1. Socionext BSP `milbeaut_defconfig` 4.4.15
[SDK] <workspace>\mv10\sources\m10v_mono\linux-bsp\linux-4.4.15\arch\arm\configs\milbeaut_defconfig
- CONFIG_FB=y, no FB driver selected explicitly (the tree has FB_FDB_DISP8M/CONFIG_FB_SOCIONEXT_FDB and mlb_ipcu_fb; for the product — per the DTS sni-gr)
- CONFIG_MEDIA_SUPPORT=y - only stock (UVC/soc_camera/vivid)
- CONFIG_SNI_IPCU=y, CONFIG_IPCU_FS=y
- CONFIG_SOUND - absent
- the drivers directory in the BSP kernel: block clk clocksource dma i2c input mailbox mmc net pci pinctrl reset sniipcu spi tty uio usb video (drivers/media ABSENT)

## 2. GoPro GP2 `milbeaut_m10v_defconfig` 4.19.124
[SDK] <workspace>\mv10\sources\hypoxic_GP2-linux-4.19.124\arch\arm\configs\milbeaut_m10v_defconfig (lines 194-209, 347, 374)
- CONFIG_MEDIA_SUPPORT=y, MEDIA_CAMERA_SUPPORT=y, MEDIA_CONTROLLER=y, VIDEO_V4L2_SUBDEV_API=y, MEDIA_USB_SUPPORT=y, USB_VIDEO_CLASS=y (a USB webcam)
- V4L_PLATFORM_DRIVERS=y + SOC_CAMERA=y (legacy stubs), V4L_MEM2MEM_DRIVERS=y + V4L_TEST_DRIVERS=y + VIDEO_VIVID=m (a test one)
- CONFIG_FB=y WITHOUT a single concrete fb driver (headless)
- CONFIG_IPCU_FS=y, CONFIG_SNI_IPCU=y
- CONFIG_SOUND is absent
- arm64 karine (HERO10): + CONFIG_IPCU_VBLK=y; [SDK] GoPro-Research\GoPro HERO10\linux_config.txt: 1178 IPCU_VBLK, 2291 MEDIA..., 2439-2443 FB=y + FB_CFB_FILLRECT=m

## 3. Ricoh GR III `milbeaut_ricoh_defconfig` / `milbeaut_ricoh_GRIII_HM_defconfig` (4.4.15)
[SDK] <workspace>\mv10\sources\ricoh-imaging_oss\GRIII_221\linux-kernel-1.21.2\arch\arm\configs\ (206-221, 273, 350)
- CONFIG_MEDIA_SUPPORT=y (only UVC/tests), CONFIG_FB=y, but in the GRIII_HM (the product) the line `# CONFIG_FB=y` is COMMENTED OUT - there is no framebuffer
- CONFIG_SNI_IPCU=y, CONFIG_IPCU_FS=y
- CONFIG_SOUND is absent

## 4. Ricoh GR IV `milbeaut_ricoh_EG1_HM_defconfig` (5.15.182)
[SDK] <workspace>\mv10\sources\ricoh-imaging_oss\GRIV_121\linux-5.15.182\arch\arm\configs\milbeaut_ricoh_EG1_HM_defconfig (302 lines in total)
- `# CONFIG_MEDIA_SUPPORT=y` - commented out; `# CONFIG_FB=y` - commented out
- CONFIG_SNI_IPCU=y, CONFIG_IPCU_FS=y
- drivers: block clk dma i2c mmc net pinctrl reset snihotplug spi tty usb - there is NEITHER a video NOR a separate sniipcu directory

## Overall conclusion
In all 4 vendor Linux configurations on the M10V:
- no V4L2 mem2mem codec, no JPEG driver, no fb driver in the products (except the BSP EVB with sni-gr), no sound drivers;
- media = a UVC input (webcam) for testing purposes;
- the IPCU is always enabled (fs + vblk) - it is a mandatory Linux<->RTOS layer.

## Provenance

- `<workspace>` — the research workspace [`Z:\proshivka`](https://github.com/n510z/z50-open-gate/blob/main/collection/README.md) (not part of the repository).
