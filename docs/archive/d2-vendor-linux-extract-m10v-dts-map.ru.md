# EXTRACT: Карта периферии M10V/SC2000A из вендорских DTS (Linux)

[English version](d2-vendor-linux-extract-m10v-dts-map.md)

> Архивный документ. Первоисточник: Z:\proshivka\isledovania\2026-12-04-video-playback\d2-vendor-linux\EXTRACT-m10v-dts-map.md.

Обозначения (теги оригинала приведены к латинским): [SDK] — вендорские исходники (путь + строка); [CODE] — статика нашей прошивки/конфигов.

Источник: [SDK] `<workspace>\mv10\sources\m10v_mono\linux-bsp\linux-4.4.15\arch\arm\boot\dts\sc2000.dtsi`,
`<workspace>\mv10\sources\hypoxic_GP2-linux-4.19.124\arch\arm\boot\dts\milbeaut-m10v*.dts*`,
`<workspace>\mv10\sources\ricoh-imaging_oss\GRIV_121\linux-5.15.182\arch\arm\boot\dts\sc2000-ricoh.dtsi`,
`<workspace>\mv10\sources\ricoh-imaging_oss\GRIII_221\linux-kernel-1.21.2\arch\arm\boot\dts\mlb01-*`.
Все compatible = `milbeaut,sc2000a` / `socionext,sc2000a`. IRQ = SPI-номер (GIC SPI, т.е. INTID = SPI+32).

## CPU/система
| Узел | reg | IRQ (SPI) | compatible | драйвер |
|---|---|---|---|---|
| gic | 0x1d001000+0x1d002000 | - | arm,cortex-a7-gic | стандартный |
| clk | 0x1d021000 (4.4: 0x4000) | - | socionext,milbeaut-m10v-ccu / mlb01-clk-regs | clk-milbeaut.c (mainline) |
| pinctrl | 0x1d022000 (+EXIU 0x1c26f000) | - | socionext,milbeaut-m10v-pinctrl | pinctrl-milbeaut.c |
| reset | 0x1b110000 (0x10+0x240) | - | socionext,milbeaut-m10v-reset | reset-milbeaut.c |
| exsint | 0x1b110f00+0x1b110014 | 281 | socionext,exsint-m10v | milbeaut_exsint.c |
| timer | 0x1e000050 | 91 | socionext,milbeaut-timer | timer-milbeaut.c (mainline) |
| timer64 | 0x1e000100 (0x308) | - (DMA hdmac 27) | socionext,milbeaut-timer64 | milbeaut-timer64.c (IIO counter) |
| pmu | - | - | arm,cortex-a7-pmu | стандартный |

## UART/SPI/I2C/PWM
| Узел | reg | IRQ (SPI) | compatible |
|---|---|---|---|
| usio-uart ch0..ch7 | 0x1e700000,010,020,030,040,050,060,070 (stride 0x10) | rx 140..147, tx 148..155 | socionext,milbeaut-usio-uart / m8m-usio-uart |
| sni_spi0..2 | 0x1e800000,100,200 (0x100) | 156,157,158 | socionext,milbeaut-spi / sni-spi |
| i2c0..2 | 0x1e003000,3400,3800 (0x400) | 101,102,103 | socionext,sni-sc2000a-i2c |
| pwm0..3 | 0x1e001000,1400,1800,1c00 (0x400) + 0x1e120000,130000,140000,150000 (0x10000) | 110/114, 111/115, 112/116, 113/117 | socionext,mlb01-pwm |

## DMA
| Узел | reg | IRQ (SPI) | compatible |
|---|---|---|---|
| hdmac0 | 0x1e100000 (0x10000) | 124..131 | socionext,mb86s7x_hdmac (mainline milbeaut-hdmac.c) |
| hdmac1 | 0x1e110000 (0x10000) | 132..139 | то же |
| xdmac0 | 0x1c250000 (0x1000) | 17,18,19,20 | socionext,milbeaut-m10v-xdmac (mainline milbeaut-xdmac.c) |

## MMC/NAND
| Узел | reg | IRQ (SPI) | compatible |
|---|---|---|---|
| sdhci1 (WiFi) | 0x1b000000 | 273 | milbeaut-m10v-sdhci-3.0 / mlb01-esdhci-3.0 |
| sdhci2 (UHS-II) | 0x1b020000 + 0x19130200 + 0x19130000 | 268, 271 | milbeaut-m10v-sdhci-4.0 |
| sdhci3 | 0x1b010000 | 265 | milbeaut-m10v-sdhci-3.0 |
| eMMC | 0x19120200 (srs) + 0x19120000 (hrs) | 276 | socionext,mlb01-emmc-5.0 |
| NAND | 0x19100000 + 0x19110000 + 0x1b110328 + 0x18000000 | 242 | cdns,hpnfc-dt |

## USB/PCIe/NET
| Узел | reg | IRQ (SPI) | compatible |
|---|---|---|---|
| usb3 (dwc3) | 0x19c00000 (0x100000), wrapper 0x1b110280 | 264 | socionext,f_usb30dr_fp_m10v + snps,dwc3 |
| usb2 | ehci/ohci generic + f_usb20dc_lfp | - | socionext,usb2m9m,f_usb20dc_lfp |
| pcie | 0x19150000 + 0x197F0000 + 0x1B111000 | 243, 245 | socionext,mlb01-pcie |
| ogma (eth) | 0x1b100000 | 279, 280 | socionext,ogma (netsec/ogma) |

## Дисплей (GR/DCORE) — ТОЛЬКО в Socionext BSP sc2000.dtsi; у Ricoh LCD отключён, включён HDMI GR
| Узел | reg (gr, dcore) | compatible | что показывает DTS |
|---|---|---|---|
| fb_gr00 (lcd-gr0) | 0x28906000, dcore 0x28905000 | socionext,sni-gr | RGBA8(0)/RGBA4(2), 10 area-спрайтов, draw_buffer_num=3, pan_step, expand_horizonal/vertical (аппаратный скейл) |
| fb_gr01 (lcd-gr1) | 0x28907000, dcore 0x28905000 | socionext,sni-gr | - |
| fb_gr10 (hdmi-gr0) | 0x28902000, dcore 0x28901000 | socionext,sni-gr | паттерны fhd-vga/fhd/4k, draw_addrss=0xA962C000 (фикс. физадрес кадра от RTOS) |
| fb_gr11 (hdmi-gr1) | 0x28903000, dcore 0x28901000 | socionext,sni-gr | - |
| fb_common | shmem GET_DISP_SETTING_ADDR_2GB, IPCU unit1 ch5/4 | - | обмен display-настройками Linux<->RTOS |

ПРУЕРЫВОВ НЕТ (0 interrupts): дисплей поллингом через TRIG-регистр DISP_DCORE_TRIG (offset 0x200).

## IPCU (Linux<->RTOS)
| Узел | reg | IRQ (SPI) | назначение (по evb GP2/GR3) |
|---|---|---|---|
| snrtos_ipcu00 | 0x1c251000 | 22,25,26,28,31,35,37,38,40,43,45,47,48 (каналы) | mailbox-каналы recv/send |
| snrtos_ipcu10 | 0x1c252000 | 31,32... | - |
| shmem sync | 0x4fe90000 (0x32) | - | синхронизация |
| ipcufs-rtos | unit0 ch2/3, буфер GET_IPCU_BUFFER_ADDR_2GB | - | корневая ФС от RTOS |
| vblk-rtos | unit1 ch1/0 | - | блочное устройство от RTOS (rootfs GoPro = /dev/nandblk) |

## ЧЕГО НЕТ в Linux-DTS всех вендоров (принадлежит RTOS)
- H.264/H.265 кодек (на M20V виден по RTOS-командам клоков HEVCC0/HEVCB0/HEVCB1/HEVCBP [SDK] GoPro-Research\GoPro HERO10\rtos socionext FJ commands...txt)
- JPEG/JEM (клок JPEG у RTOS), I2S/аудио (AUM0..AUM5 у RTOS), GPU2D (клок у RTOS), DIPIXELCLK0/1 (дисплейный пиксель-клок), ISP/сенсор, JIT, watchdog (sp805 только на karine), MXIC
- Итог: в Linux-DTS M10V НЕТ ни одного узла видеотракта.

## Сверка с картой Z50 [CODE]
| Блок | Z50 | M10V вендорский DTS | совпадение |
|---|---|---|---|
| GIC | 0x04301000 | 0x1d001000 | НЕТ |
| кодек | 0x24070000 | отсутствует в DTS | - |
| дисплей DCORE | 0x20140000/0x20144000 | 0x28905000/0x28901000 | НЕТ (но относительная схема dcore->gr0(+0x1000..2000)->gr1 та же) |
| OSD GR-слой | 0x20146000 (OSD0), 0x20147000 (OSD1) | gr00 0x28906000, gr01 0x28907000 | смещения внутри блока совпадают (gr0 = dcore+0x1000, gr1 = gr0+0x1000) |
| SD | 0x2A100000/0x2A200000 | 0x1b000000/0x1b020000/0x1b010000 | НЕТ |
| USB | 0x2AA00000 | 0x19c00000 | НЕТ |
| UART | 0x2C090020 | 0x1e700010 и др. | НЕТ (но stride/структура usio та же: база канала + оффсет 0x10..0x20) |

Вывод: Z50 = M10V-семейство (SC2000A-класс), но абсолютные базы другой ревизии/SKU. Вендорские DTS использовать как СТРУКТУРНУЮ карту (набор блоков, их layout, драйверы), НЕ как адресную.

## Первоисточники

- `<workspace>` — рабочее пространство исследований [`Z:\proshivka`](https://github.com/n510z/z50-open-gate/blob/main/collection/README.ru.md) (в репозиторий не входит).
