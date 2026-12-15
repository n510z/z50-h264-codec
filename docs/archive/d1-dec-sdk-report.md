# D1: H.264 decoder protocol (the M-10V SDK + Z50 EG C2.60 firmware) and the Linux driver project

[Русская версия](d1-dec-sdk-report.ru.md)

> Archival document. Original: [`Z:\proshivka\isledovania\2026-12-04-video-playback\d1-dec-sdk\REPORT-RU.md`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/isledovania/2026-12-04-video-playback/d1-dec-sdk/REPORT-RU.md), 2026-12-04.

Date: 2026-12-04. Nothing was executed on the camera, nothing was flashed or downloaded; only reading of the sources/the image and local scripts (in `<tmp>\z50-video\d1\`, copies in this folder).

Tags: [CODE] statics of our firmware/configs, [SDK] vendor sources (path+line), [CAM] camera/logs (here — only others' verified data from earlier reports), [HYP] hypothesis/estimate. The EG image: `<workspace>\emulator\firmware\extracted\z50-eg-stock.bin`, base 0x10020000 (local copy `<tmp>\z50-video\d1\eg.bin`).

Basis: the report `<workspace>\isledovania\2026-12-04-Z50-H264-PLAYBACK-RU.md` is not repeated; here its conclusions are deepened and mostly independently confirmed by disassembly.

---

## §0. Short answers

1. **The decoding pipeline** (the SDK, the same class as EG): the CPU (CA7) parses the MP4/MOV container (`media_meta\mp4\demux`), converts AVCC to AnnexB (replaces the 4-byte NAL lengths with the start codes 00 00 00 01) and feeds one frame at a time (address, size, PTS/DTS) into the «VCPB» FIFO (32 banks). The hardware block (Ribery, page 0x24070000) parses the stream itself, keeps the reference frames in its own YCC area (the «VDPB» banks) and puts the finished frame into one of the banks. Initialization: clocks+reset → the port/bank map into the bridge registers → «boot» → the 34-word parameter block → start. In EG **nobody loads the microcode** — the codec is started by the command 0xC00=0x800 (a ROM boot inside the block); this greatly simplifies the driver.
2. **Formats**: input — an AnnexB byte stream (one access/frame per VCPB, up to 32 in the queue). Output — YCbCr420 RP 8 bit, two planes with independent addresses (the NV12M equivalent): width aligned to 128, rows to 32, a bank to 16 KB; the C-plane stride = [0x4D4] from the bank base. The SC2000 specification limit — 4Kp30 (H.264 and HEVC) [SDK AD04-00113-3E]; the SD/HD/4K set of sizes — the RB_SIZE constants in RB.h:115-184.
3. **The frame path to the display**: two modes. (a) «ribery_output»: the decoded frame size == the LCD size and no rotation → the VDPB bank address is handed straight to the MAIN/L-layer of the display (`BF_Disp_Set_Main_Addr`, format IFMT=4 YCC420 RP8, NBT=512, LVFM=1) — **true zero-copy, the display scans the codec bank**. (b) otherwise — a software/IIP resize into a separate display area. Bank switching — on VSYNC, via LIBCTL. On our LCD the L-layer is already described in `lcd_sequence.txt` (bases 0x20144200..0x20144264); the full register list — §3.
4. **Clocks/power**: [SDK] the Ribery clock = CLKSEL12.RIBCLK (0x1D02102C, 5 bits: 466.67/350/233/116/58 MHz), the gate CLKSTOP8.RIBCK (0x1D021070, bit 0) + the RIBAH bus (bit 2); reset CRRRS.RIBSR (0x1D021090, bit 0); power PMU `E_DD_PMU_PD_TYPE_H264` (=4). On the Z50 the windows are different: EG enables a group of gates by writing `[0x04280078]=0x73FFFFFF, [+0x7C]=~0, [+0x80]=0x01FFC1FF, [+0x84]=0x31FFFFFF, [+0x88]=0x4EE` (FUN_10053884) + the PLL gate 0x04287000. The concrete codec bit is not visible from statics; the main candidate [HYP] — **0x04280088 bit 10** (in pgdump r89 0xEE reads back with 0x4EE written — exactly one bit differs).
5. **The IRQ numbering is confirmed**: the name table = the GIC SPI numbers: SD_0=198, USB=204, UART2=158/159 — exactly matching our DTS `<0 198 4>`, `<0 204 4>`, `<0 158/159 4>`. Hence `78:H264` = SPI 78 → INTID 110 = SPI+32 = 0x6E, which matches `int_register_helper(0x6e, …)` in EG. **For the DT: `interrupts = <0 78 4>;`** (trigger 4=level? [HYP] — to be clarified from behavior; SD also has 4).
6. **The Linux driver**: V4L2 stateful mem2mem, the template — coda (the same school of «ring bitstream+banks», Chips&Media) + rcar-vpu (a minimal stateful one without firmware) + hantro (the structure). No microcode is needed. Estimate: the skeleton — days, the first decoded frame under Linux — weeks, full stateful (ref-frames/flush/dynamic resolution) — 1-2 months (part-time). The three main risks: (1) the block clocks/power under our boot (SAPP gates), (2) the semantics of the «port map» 0x438/0x43C and of the VDPB bank table, (3) the contents of the 34-word parameter block (taken from the stock RAM with the probe).
7. **Zero-copy**: a VDPB frame → the L-layer (NV12M addresses in LYSA/LCSA), the UI stays in GR0 (we already have `lcd-mode rgba`). The scaler for >720p — **the L-layer LRSZ** (hardware M/N, LRSZ0..3 at 0x20144400-0x2014440C), IIP not needed.
8. **To measure first**: the read-only CODECSNAP probe in stock (the §8 specification): the whole 0x24070000 page + the gates 0x04280074-0x0428008C + the RAM structures (the pool 0x119E1D60, the parameter table *(0x119E1E20), the ring 0xC1D44808) + the L-layer, in the states «menu / play 1080p / play 4K / pause / stop».

---

## §1. The decoding pipeline in the SDK

### 1.1 Tasks and the data flow

All paths: `<workspace>\mv10\sources\m10v_ca7_rtos\target\cpu_tkernel\basefw\` (below `[SDK] basefw`).

| Task | File:line | Role |
|---|---|---|
| `H264_Decode_ENT_Main` | fj/movie/h264/src/h264_decode.c:127 | «entropy»: waits for samples from the host, frees a VCPB (`H264_Ribery_Dec_VCPB_Free`), queues a VCPB (`h264_decode_set_vcpb`, :2521) — the table {serial, PTS, DTS, pic_size, pic_addr} (the T_RB_INFOTABLE_VCPB structure, rb/include/RB.h:1638-1644) |
| `H264_Decode_CC_Main` | h264_decode.c:355 | codec control (start/stop/pause/flush, the mp4dec_play_func table :107) |
| `H264_Decode_DISP_LCD_Main` | h264_decode.c:939 | showing on the LCD: takes a VDPB bank, the display area address (`H264_If_Play_Notify_LCD_UPDATE` :1099 → `Host_H264_Notify_Lcd_Update`), a resize if needed, `H264_Movie_Lcd_Update` :1119 |
| `H264_Decode_DISP_HDMI_Main` | h264_decode.c:1162 | a separate HDMI branch (the same template, updates via the `Im_DISP_*` of the second instance) |
| `h264_decode_init_param` | h264_decode.c:2230 | full init: bridge_common (the work0/1/2/stream addresses + the tops of the SDRAM channels), bridge_port (assigning the bridge ports to the channels A/B/C, :2297-2358), `H264_Ribery_Initialize`, the YCC bank table, `H264_Ribery_Dec_InitParam_Set` + `H264_Ribery_Dec_Start` (:2415-2417) |

PTS: set by the host in the VCPB table; Ribery returns it in the VDPB table (T_RB_INFOTABLE_VDPB, RB.h:1647-1653: serial, VCPB_serial, PTS, DTS, err_code). The PTS-based showing is led by the DISP task (`h264_decode_search_display_index` :2741).

### 1.2 Ribery: boot and the microcode

`h264_ribery.c` (fj/movie/h264/src/h264_ribery.c):
- `H264_Ribery_Initialize` (:797): the IRQ callbacks (`RB_Int_Set_Callback`, wdt+dec/enc, :818-820) → PMU On (`H264_Movie_Ribery_PMU_Setting`, :822, h264_movie.c:1146, `Dd_PMU_PD_On(E_DD_PMU_PD_TYPE_H264)`) → `H264_Ribery_Clock_Start` (:825) → `h264_ribery_init_bridge` (:583) → `RB_Int_Set_Enable(0xFFFF)` (:835) → `RB_Cpu_Firm_Unlock_Start` + **`RB_Cpu_Firm_Download(RB_CODEC_DEC)`** (:843-848) → `RB_Cpu_Boot` (:853) → wait for the BOOT_END flag.
- RB_CODEC_DEC = 1 (rb/include/RB.h:79). **The RB_* implementation is closed**: the tree has only headers (rb/include/RB.h, RB_nonSlice.h — API declarations :1583-1641); the sources of `RB_Cpu_Firm_Download`/`RB_Bridge_Set_MemoryMap_DecCommon` and the firmware binary are **not** in the SDK (the rb directory contains only include; verified with ls).
- The decoder work-area sizes (RB.h:419-433): work0 12 MB, work1 23 MB, work2 23 MB; the decoder YCC area = 20 banks (RB_MAP_BNK_DEC_YCC=20, RB.h:434) of y_bank+c_bank each; for 4K QFHD: Y 0x7F8000 + C 0x3FC000 ≈ 12.53 MB/bank (RB.h:544-549) — matches the «12.53 MB buffer» from the Ricoh GR4 4K mode (a cross-confirmation).
- The address map: `T_RB_BRIDGE_MAP_COMMON` (RB.h:1262-1268): ch0/ch1_top_addr, strm_bank, work0/1/2/stream (address+channel). An example of a vendor layout (board/sdram/include/sdram_map_movie_play_define.h:27-91): RIBERY0 0x78F80000 (12 MB), RIBERY1 0x77880000 (23 MB), RIBERY2 0x76180000 (23 MB), STREAM 0x74180000 (32 MB), YCC play 0xB7740000 (316 MB) — this is not the Z50 (different memory there), but the scales are useful.

### 1.3 IRQ and events

- `h264_ribery_dec_intHandler` (h264_ribery.c:207): `RB_Int_Get_Status/ErrStatus` → the bit layout (BOOT_END 0x0800, RESET_END 0x0200, START_END 0x0100, STOP_END 0x0400, DONE 0x1000 = a VDPB is ready, FREE 0x2000 = a VCPB is free, FIFO_* 0x0001/2/4/8) → OS flags (`FLG_H264_DEC_VDPB_COMP` etc.) → `RB_Int_Clear_Status`.
- A decode error: `RB_MAP_ADR_DEC_MVCPU_ERROR_INFO` = work0+0x8480, SVCPU +0x8484, EX_MV +0x8488, EX_SV +0x848C (RB.h:1227-1230).

### 1.4 Who parses the container

The CPU. [SDK] target/cpu_tkernel/media_meta/mp4/demux/src/demux.c: reads avcC («SPS/PPS Infomation by H.264 avcC», :92), when feeding a sample **replaces the 4-byte NAL lengths with the start codes 00 00 00 01** (:1346, :1403, :1420, :1797-1817), adds an AUD. The host calls `H264_Decode_Video_Stream_Set(store_num, {stream_address, stream_size, pts, dts, stss, stream_end_flag})` (h264_decode.c:1741-1803) — one frame at a time. That is, the block consumes **AnnexB** and parses SPS/PPS/slices itself and manages the reference frames → it is a **stateful** decoder.

---

## §2. Formats and limits

**Input**: H.264 AnnexB (see §1.4); a max NAL unit size table of 11 entries (RB.h:344). The queue: up to 32 VCPB (RB_VCPB_INFO_TABLE_NUM=32, RB.h:365), the host sample table — 500 (h264_decode.h:20). The VDPB table up to 256 entries (RB_VDPB_INFO_TABLE_NUM=256, RB.h:366); the actual number of frame banks is set by the `bank_num` parameter (T_RB_INITPARAM_DEC, RB.h:1503-1511: size, framerate, scan_mode, trick, keep_idx, bank_num, self_rec_play).

**Output**: a YCC bank: width align 128, y/c_lines align 32, the bank size a multiple of 16 KB; tb_flag (top/bottom) is disabled in play (h264_decode.c:2388). The format — YCbCr420 RP 8 bit (proof: `BF_Disp_Set_Main_Addr` for «video» sets `IFMT=YCC420_RP_8BIT, NBT=512BYTE, PKGDV=0, LVFM=1`, fj/disp/src/disp.c:1452-1456 — that is, the VDPB bank is scanned by the display directly as 420 RP8). The 10-bit pack is not used for decoding in play (a 420 10bit pack display format exists, LIDT.IFMT=7, im_disp.h:121, but the play path does not set it).

**Sizes**: the enum `E_H264_IF_IMAGE_SIZE_*` up to 4096x2304/3840x2160 (h264_if.h:105-145); the level up to 5.2 (h264_if.h:207-219); the RB_FR frequencies up to 240fps (RB.h:187-232; for decoding the framerate is a scheduler parameter). The SoC limit: **«Video Codec H264 4K p30 / HEVC 4K p30»** [SDK] `<workspace>\mv10\socionext-docs\extracts\AD04-00113-3E_Milbeaut_SC2000.txt:54`; the Ribery build in the SDK carries the 12.5fps-support flag (CO_RB_12_5FPS, RB.h:31) — that is about encode modes, not a decode limit. For our task (YouTube ≤1080p30) the headroom is huge: per the same specification the IIP is 1.2 Gpix/s, and the decoder 4K30 ≈ 248 Mpix/s.

**Stride/alignment for 720x480 on the Z50** [HYP, calculated from RB.h:443-452 and 478-483]: width'=768 (align 128), y_lines=480, c_lines=256(?): the Y bank 0x5C000, the C bank 0x38000, the C stride from Y = 0x5C000 (the value in the stock 0x4D4 register will show it exactly).

---

## §3. The frame path to the display (registers)

### 3.1 SDK: two branches

`h264_decode_display_image` (h264_decode.c:2815-2962):
- `ribery_output=TRUE` (the frame size == the LCD and no rotation; the decision in H264_Decode_DISP_LCD_Main :962-977): `disp_addr = dec_addr` (:2841-2844) — **the display shows the codec bank directly**, without a single copy.
- otherwise `H264_Movie_Rec_Resize` (h264_movie.c:546): locks the IIP resources «afn» (the polyphase resizer) and «sl» (scaling list) via `BF_IIP_Res_Config_Lock_BaseFW` (:588-680) — that is, **the 4K→720x480 downscale in stock is done by the IIP resizer**, not the display. (Our variant is simpler — the display LRSZ, see §7.)
- then `H264_Movie_Lcd_Update` (h264_movie.c:879-906): `BF_Disp_Set_Main_Addr(disp_id, {y_addr, cbcr_addr}, format, COLOR_SPACE_601, global_width)`; format = `E_BF_DISP_IMAGE_FORMAT_VIDEO` (0xFF → IFMT=4+NBT512+LVFM1) or `E_BF_DISP_IMAGE_FORMAT_420` (4). Waits for VSYNC (`BF_Disp_Wait_Vsync`, :915).

`BF_Disp_Set_Main_Addr` (fj/disp/src/disp.c:1408-1634) — the exact sequence:
1. `Im_DISP_Get_Input_Data_Transfer` (LIDT), editing: `IFMT`, `NBT=512BYTE(2)`, `PKGDV=0`, `LVFM=1` for video (:1450-1461);
2. `Im_DISP_Set_Output_Parameter_Reflect_Enable(OFF)` — **RPGEN** (:1464) + DSB;
3. `Im_DISP_Set_Input_Data_Transfer` (LIDT) (:1467);
4. the Y2R matrix (:1479), `Im_DISP_Set_Lfd(global_width)` (:1490), the size (:1501);
5. the bank: `Im_DISP_Get_Main_Bank_Monitor` → invert (0↔1, :1504-1520);
6. `Im_DISP_Set_Addr(bank, {y,c})` — the LYSA/LCSA of the selected bank (:1600), DSB;
7. `Im_DISP_Set_Main_Bank(bank)` — **LIBCTL** switching on vsync (:1612);
8. `Im_DISP_Set_Alpha_Value(0xFF)` if an enable was awaited (:1616-1620);
9. RPGEN back ON (:1629).

### 3.2 The concrete L-layer registers on the Z50 (LCD instance 0x20144000)

Cross-check: [SDK] `MILB_Header/include/Image/__jdsdisp_lch.h` (the full map, lines 10-563) against our replay [CODE] `<workspace>\линукс\out\linux-r98-responsive\src\lcd_sequence.txt` (lines 98-129) and [CODE] `<workspace>\линукс\lcd_sequence.txt`. The Z50 offsets match the SDK from +0x400 on; the IDT block on the Z50 is one word denser (a single LIDT, LISIZE +0x204):

| Z50 address | SDK name (offset) | fields | value in our replay / what to write |
|---|---|---|---|
| 0x20144000 | LRST (+0x0000) | SR | 1 = a soft reset of the channel |
| 0x20144100 | LTRG (+0x0100) | TRG | the parameter-reflect trigger |
| 0x20144110 | LRPGCTL (+0x0110) | RPGTMG | the RPG moment (the replay writes 1) |
| 0x20144200 | **LIDT** (+0x0200) | IFMT[4:0], NBT[9:8], IFEW[13:12], LVFM[14], CACHE[19:16] | currently 0x00300000 = IFMT=0 (YCC422 RP8), CACHE=3. **For the video path: 0x00034204** = IFMT=4 (YCC420 RP8) + NBT=2 (512B) + LVFM=1 + CACHE=3 [HYP, calculated from disp.c:1452-1461] |
| 0x20144204 | **LISIZE** (+0x0204) | IHSIZE/IVSIZE | 0x01E002D0 = 720x480 |
| 0x20144210..0x1C | **LYSA[0..3]** (+0x0210) | YSA — the Y addresses of the four banks | replay: bank0 = 0xDFE00000 |
| 0x20144220..0x2C | **LCSA[0..3]** (+0x0220) | CSA — the C (CbCr) addresses | replay: 0xDFE80000 |
| 0x20144240 | LYHGA (+0x0240) | YHGA — the Y stride | 0x2D0 (720) |
| 0x20144250 | LCHGA (+0x0250) | CHGA — the C stride | 0x2D0 |
| 0x20144260 | **LIBCTL** (+0x0260) | IBEN, IBSET, IBMNT | replay 0; for a bank swap: IBEN=1, write IBSET |
| 0x20144400 | LRSZ0 (+0x0400) | RSZSL | replay 0; 1 = the bilinear scaler |
| 0x20144404 / +0x08 | LRSZ1/2 (+0x0404/08) | HRSZM/N, VRSZM/N (+0x040C HCSTA/VCSTA crop) | replay 0x00000101 (M=N=1, 1:1); for 1920→720: HRSZM/N = 3/8 [HYP] |
| 0x201444A0..B7 | LY2R[0..2] (+0x04A0) | the Y2R matrix | already written (BT.601) |
| 0x201444C0 | LTBLASET (+0x04C0) | gamma/tables | 0x404 in the replay |
| 0x201444D0..E7 | LCC[0..2] (+0x04D0) | contrast/color | — |
| 0x201444F0 | LGMMD (+0x04F0) | the gamma mode | 0 |
| 0x20144500 | **LALP** (+0x0500) | ALP | 0xFF (the replay); the transparency of the video underlay |
| 0x20144600 | LDSTA (+0x0600) | the DSH/DSV position | 0 |
| 0x20144604 | LREVDISP (+0x0604) | HREV/VREV | 0 |

Blending with GR: the DCORE BLDCTL = 0x20145480 (the replay writes 0x2310 — a blend configuration is already in place), R2Y 0x20145490.., YCAL 0x201454B0. The DCORE VSYNC interrupts: INTE/INTF 0x20145210/0x20145214 (the replay writes 0x0011F1F1).

Cross-check with `im_disp.h`: the L-IFMT codes :116-125; the GR formats :278-284; the default «MAIN=YCC422_RP_8BIT + OSD=GR RGBA8888» im_disp.h:5370. The HDMI branch (h264_decode.c:1162, h264_movie.c:935 `H264_Movie_Tv_Update`, reading `D_IM_DISP_LIDT_IFMT_RIBERY`/`YCC420_RP_8BIT` and `Im_DISP_Ctrl_Main_Layer`/`Set_Matrix`/`Get_Main_Bank`/`Set_Addr`/`Set_Main_Bank`) — the same mechanism on instance 0x20140000.

---

## §4. Clocks, power, reset, memory, IRQ numbering

### 4.1 SDK (M-10V, the 0x1D021xxx windows)

- **The codec clock**: `Dd_Top_Set_CLKSEL12_RIBCLK` (MILB_API/include/dd_top.h:1425-1426; the RIBCLK field 5 bits, `_chiptop.h:216-218`, the register CLKSEL12 = **0x1D02102C**). The variants [SDK] fj_top.h:622-631: 466.666 (=1400/3), 350, 233.333, 116.666, 58 MHz, OFF. On a frequency change the driver gates it itself: stop → change → start (fj/system/src/top.c:1866-1889).
- **The gate**: `Dd_Top_Set_CLKSTOP8_RIBCK` (dd_top.h:1943-1944; CLKSTOP8 = **0x1D021070**, bit 0 = the core, bit 2 = the RIBAH bus, `_chiptop.h:562-568`; D_DD_TOP_RIBCK_BIT = 1<<0, dd_top.h:185). The ME macro: CLKSTOP7.MECK bit 24 (dd_top.h:180, 1936-1937).
- **The reset**: CRRRS.RIBSR bit 0 (dd_top.h:2204-2207; CRRRS = **0x1D021090**, `_chiptop.h:762-767`): 1 = request a reset, 0 = release it.
- **The power**: the PMU domain `E_DD_PMU_PD_TYPE_H264` (=4; dd_pmu.h:35-43; the neighbors: HEVC_PROC0=0, HEVC_ENCODE=2, HEVC_DECODE=3). The Dd_PMU_PD_On implementation is closed (the file is not in the tree).
- The application layer turns the clock on via `image_clock.rib` (top.c:2614-2628: `BF_H264_User_Set_Codec_CoreMode(image_clock.rib_core)` + CLKSTOP8/CLKSEL12).

### 4.2 EG Z50: who enables it (the SAPP step)

`FUN_10053884` (the core of the syscall layer; disassembly in `dis_log_thumb.txt` of this folder) — wrote:
- a config structure into RAM (base 0x119AB598, fields +0x138..+0x14C, masks +0x28);
- the clock gates: `[0x04280078]=0x73FFFFFF` (`mvn r5,#0x8C000000`), `[+0x7C]=~(sign extension of a config bit)` (0 in this run), `[+0x80]=0x01FFC1FF`, `[+0x84]=0x31FFFFFF`, `[+0x88]=0x04EE`;
- then the PLL gate: `[0x04287000]=0|0x1000`, `[+0x10]=0xA1`, polling `[+0x04]` bit 0, `[+0x04]=1`; and the second block 0x04281000 (the constants 0x00980009, 0x00860B70 etc. — matching our lcd_sequence.txt:3, 151).

**Which bit is the codec?** Not visible from statics (one mask over 5 words). An indirect argument [HYP]: in pgdump r89 (the previous research series, `coord-pgdump\pgdump-r89-20261203-clock-pages.txt`) on Z50/Linux `[0x04280088]=0xEE` reads back with SAPP having written `0x4EE` — exactly bit 10 differs; the other words read back as written (or with the expected difference of the «running» clocks). The candidate: **0x04280088 bit 10 = the codec clock/head** — checked by CODECSNAP (§8) in one run.

### 4.3 Domain windows and DDR addressing

- `0x04281040` (Linux dd900900, bit 13=0) — see the earlier reports; no direct relation to the codec found from statics.
- **No addressing/decimation restrictions were found**: EG writes **full 32-bit physical addresses** into the banks/rings (see §5.4: a register pair receives a value from the client structure without shifts; the encoder analogues 0x102ab374/0x102ab2fa are the same helpers). The upper byte (the {lo,hi} pair) — read by CODECSNAP just in case (the Z50 DDR is < 4 GB, hi expectedly 0).

### 4.4 IRQ numbering (a hypothesis check)

The name table (`<workspace>\mv10\evidence\irq-name-table-z50-z6-z30.txt`, the eg1630_026000 section) against our DTS [CODE]:

| name in the table | No. in the table | DTS | conclusion |
|---|---|---|---|
| SD_0 | 198 | `<0 198 4>` | the table number = the GIC SPI |
| USB | 204 | `<0 204 4>` | = SPI |
| UART_2_RX/TX | 158/159 | `<0 158 4>, <0 159 4>` | = SPI |
| SD_11 | 201 | the Wi-Fi SDIO `<0 201 4>` | = SPI |
| **H264** | **78** | — | INTID = 78+32 = **110** = 0x6E = the argument of `int_register_helper` in 0x102bed3c [CODE] |

**The DT cell for the codec: `interrupts = <0 78 4>;`** (INTID 110; the type 4 — like the neighbors [HYP], clarify the polarity from the actual behavior).

---

## §5. What the Z50 firmware actually does during playback

### 5.1 Modules and names in EG [CODE]

- the strings `MoviePlayApplicationServiceMain.c` @0x1039EC70, `MoviePlayApplicationService.c` @0x104B2C08; the module table @0x11E0AEF8 contains `AH264Driver`; the task table @0x11E0C44C — `H264DINT`.
- the event string table @0x1052CF88 / strings @0x1052CFBC: `DECEVENT_H264BUFFER0_EMPTY` (0), `DECEVENT_H264BUFFER1_EMPTY` (1), `DECEVENT_FRAME_DECODED` (2), `DECEVENT_DEC_ERROR` (3), `DECEVENT_VD_QUEUE_OVERFLOW` (4), `DECEVENT_AXI_ERROR` (5), `DECEVENT_SAVED_OR_RESTORED` (6), `DECEVENT_DECODE_END` (7). This is also the decoding of the `local_60` values in the handler 0x104D5842.

### 5.2 The interrupt handler 0x102BED12 (disassembled, Thumb)

```
r1 = [0x24070C28]                 ; STATUS
[0x24070C30] = r1                 ; ACK (the same register)
r0 = [0xC1D44800+0x80]            ; the record idx
r0 = (r0+1) mod 32
[0xC1D44800 + r0*4] = r1          ; a 32-word ring
[+0x80] = r0
wake(task 0xC1D44748, flag 1)     ; 0x10172E60
```
Registration: 0x102BED3C: `bzero(0xC1D44808, 0x88)`, `int_register_helper(0x6e, 0x102BED13)`, `FUN_1003594C(0x6e, 0xFFFFFFFF)` (enable). The task is created by 0x102BECDE (`FUN_10172E32(0xC1D44748, 0x102BECA5, …)`, the flag `H264EV1` @0xC1D4477C).

The task handler 0x102BECA4: from idx+0x84 down to idx+0x80 takes the words from the ring, zeroes the slot and calls `[the global callback]` (set at 0x104D5CEA → 0x104D5BB9) with r0 = the status word.

### 5.3 The callback 0x104D5BB8 and the dispatcher 0x104D636E

- The callback: writes the ACK (0xC30) once more when the status has `bit 24`, sets the mask `0xC24 = 0x80`, writes the enable **0x464** (0x0/0x10; for an encoder context — 0x454), then `FUN_104D636E(context, status, …)`: `type==1 → FUN_104D5842` (the decoder), `type==2 → FUN_104D5356` (the encoder). The context pool @0x119E1D60, 2 slots (a byte at +8: 1=dec, 2=enc; registration: 0x102BF310/0x102BF2D2 — dec, 0x102BF22E/0x102BEF22 — enc).
- **0x104D5842 (the decoder, disassembled)** — the bit layout of the status 0x24070C28 (bits numbered from 0):
  - **bit 20 = FRAME_DECODED**: reads `[0x24070FC0]` → the bank idx (5 bits), `[0x24070D08]` → the dimensions in MBs ((byte0+1)*16 × (byte1+1)*16), `[0x240704D4]` = the C offset inside the bank; the bank address = `client+0x14 + idx*4` (a table of up to 32 VDPB addresses in the client object!); the frame size = `(wMB*hMB*0x300)/2` bytes (= w*h*1.5); puts {size, y, c} into the context and sends event 2 to the client (via `[obj+4]` — the vtable, 0x104ED59E).
  - bits 16/21 → event 1 (H264BUFFER1_EMPTY), bits 19/22 → event 0 (H264BUFFER0_EMPTY) — the data {from context +0x8C/0x90 or +0x94/0x98} (the input buffer address/size, set by 0x104D5DDC);
  - bit 17 → reads/writes back `[0x240704FC]`, event 5 (AXI_ERROR); bit 18 → event 3 (DEC_ERROR); bit 24 → a save/restore loop (event 6, waking the task);
  - at the end the ACK again: `0xC30 = the status`.
- **The flush/last frame 0x104D5AF8**: `[0xC00]=0x80`, polling `0xFC0` bit 24, reading the bank/dimensions as above, an event to the client, `[0xC00]=0x1000`, event 7 (DECODE_END).

### 5.4 Writing the decoder registers (the 0x24070000 page)

Helpers: read 0x102BED0A `*(0x24070000+off)`; write 0x102BF612 `*(0x24070000+off)=val`. The offsets found (decoder; in parentheses — the encoder ones from the same functions):

| offset | role (evidence) |
|---|---|
| 0x404 / 0x408 | the context config (102AB3D6: from the session structure) |
| 0x438 / 0x43C | **an indexed table of port/plane addresses**: 0x438 = the index (bits: 0x40*group + 0x20*set + 4*i + 2*type), 0x43C = the value (102AB2FA); an analogue of `RB_Bridge_Set_MemoryMap_Port` |
| 0x440 | the YCC bank config + gate (bit 0 busy-polling; 102AA77A: `<<12` = the number of banks) |
| 0x454 (enc) / **0x464 (dec)** | the context enable (0x104D5BB8, 0x104D5DDC, 0x104D5E92; bit 0x10 — «start») |
| 0x470/0x474, 0x478/0x47C | the pairs «input stream ring address» (core A / dual-mode) — written with a gate and a bit-0 poll |
| **0x490/0x494, 0x498/0x49C** | **the decoder pairs of the input-ring addresses** (102AB374 when ctx+0x18==-1): 0x490 ← word1 (gate+hi?), a bit-0 poll, 0x494 ← word0 (lo/addr); 0x498/0x49C — the second buffer. Note: the QEMU model treats 0x490/0x49C as sizes — the EG code is more authoritative [HYP: lo/hi or addr/size — CODECSNAP will decide] |
| 0x480 | the context sizes/flags (102AB3D6: bits 0..14 from the structures) |
| 0x4A4 = 0; **0x4B0/0x4C4** (ring 0 ptr/size); **0x4B4/0x4C8** (ring 1) | the NAL rings (102AB3D6) |
| 0x4B8 | the [0x22] parameter before the parameter download (102BF7D0) |
| 0x4F0 | the masks of the 4 IRQ classes (RMW bits 0..3: 0x102BF410/43A/464/48E) |
| 0x4FC | the AXI error status (read on bit 17, written back) |
| 0xA40-0xA7C, 0xC40-0xC7C, 0xCE0, 0xDDC | **the 34-word parameter block** (102BF7D0) from the table `*(0x119E1E20)` |
| 0xBD0-0xBE0 | the 5 values 0x46,0x45,0x4C,0x53,0x54 (102BF91C) |
| 0xC00 | the commands: 0x400 (the parameter-download mode), **0x800 (boot)**, 0x1000, 0x2000 (0x104D60BA), 0x4000 (0x104D5F3E), 0x8000 (stop, 0x104D6062/0x104D61CE) |
| 0xC20 | the readiness status (bit 4 busy at 0x400) |
| 0xC24 | the IRQ mask (0x80) |
| **0xC28 / 0xC30** | STATUS / ACK |
| 0xD08 | [EG read-only] the frame dimensions in MBs: [7:0]+1 width, [15:8]+1 height |
| **0x4D4** | [read] the C offset inside a VDPB bank (= the size of the Y part) |
| **0xFC0** | [read] the FIFO pointer: [4:0] = the bank number of the last frame; bit 24 — the «data present» sign during a flush |
| 0xE00/0xE04 and 0xE00-0xEAC | encoder ones (width/size/config; 0x102AAC10) |

### 5.5 The codec microcode in the image

**Not found and, judging by the code, not existing as a downloadable binary**: the initialization sequence 0x104D5CEA → 0x102BF530 (`0xC00=0x800`, a delay of 50 iterations, an RMW of 0x4F0, waiting for the H264EV1 flag, `0x454=2`) — this is the boot/release of the built-in core (ROM). Then 0x104D5F92/0x104D61CE: `FUN_102BF7D0(*(0x119E1E20))` — the 34 parameter words (see 5.4), `0xC00=0x1000`, `0x464|=0x10`, `0x440` (the banks), 0xBD0-BE0, `0x454=2`. A search for the strings `RIBERY/RB_CODEC/Ribery` across the whole image — 0 occurrences [CODE]. In stock the VCPB/VDPB addresses live in the client object (+0x14 — the bank table) and in the context (+0x8C..+0x98 — the input rings) — captured by CODECSNAP.

### 5.6 What this means

The EG decoder = a thin layer over the block: feed the port/bank map → boot → the parameters → the input rings → the VCPB entries (the 0xFC0 queue) → catch 0xC28/bit 20 → the frame address from one's own bank table → `BF_Disp_Set_Main_Addr`. All the «smart» part (SPS/PPS/ref-frames/deblocking) — inside the block.

---

## §6. The Linux 6.1 driver project (V4L2 stateful m2m)

**The model**: a stateful decoder (Documentation/userspace-api/media/v4l/dev-decoder.html) — the block parses the stream itself and keeps the reference frames, the host only feeds AnnexB. The stateless Request API is not needed.

**The reference drivers for the structure** (from mainline, in decreasing order of usefulness):
1. `drivers/media/platform/chips-media/coda*` — the same class of hardware «ring bitstream + frame banks + FIFO on IRQ», a clean stateful m2m framework (v4l2_m2m, bitstream ring, ctx-queues). We take the queue scheme and the «sequence of work».
2. `drivers/media/platform/renesas/rcar-vpu/rcar_vpu.c` — a minimal stateful H.264 decoder without firmware (~1300 lines): the best «one file + vb2 + IRQ» template.
3. `drivers/media/platform/verisilicon/hantro*` — the formats/CTRL structure (V4L2_CID_MPEG_VIDEO_H264_SPS/PPS not needed — the block does it itself), bonuses: the ready-queue, buf cleanup.
4. VB2: `videobuf2-vmem2mem` + `vb2_dma_contig` (dma-contig without an IOMMU — we have no IOMMU in the DT).

**The mandatory components**:
- **The DT node** (into our board.dts, only as a draft — edited by another session):
  ```
  h264@24070000 {
      compatible = "nikon,z50-h264";
      reg = <0x24070000 0x1000>;
      interrupts = <0 78 4>;
      memory-region = <&codec_cma>;
  };
  ```
  + `reserved-memory` for `codec_cma` (for example 96-128 MB: 4-8 1080p banks of ~3 MB each + 4K tests of 12.5 MB each + the VCPB).
- **Clock/reset/power**: there is no ready clock driver — propose **simple stubs**: in probe write the 5 gates 0x04280078/7C/80/84/88 (the FUN_10053884 values) and the PLL gate 0x04287000 (the §4.2 sequence) via a separate syscon node `nikon,z50-clock-glue` (reg 0x04280000 0x1000 + 0x04287000 0x100); reset — if an analogue of CRRRS exists (look for it in CODECSNAP: EG does not touch the decoder reset — hence after stock the block is in a working state, and after a cold start a reset is not mandatory).
- **Memory**: all the VDPB banks and the VCPB — dma_alloc_coherent/WC from CMA (is the codec a coherent master? unknown [HYP]; safe: alloc coherent, cache-ops not needed; if it turns out non-coherent — dma_sync_single_* is enough, NEON not required).
- **IRQ** (INTID 110): hardirq: `status = readl(0x24070C28); writel(status, 0x24070C30);` + `disable_irq`/wake threaded. Threaded: bit 20 → {idx = 0xFC0&0x1F; dims = 0xD08; c_off = 0x4D4; y = bank_table[idx]; c = y + c_off; size = MBw*MBh*384} → vb2_buffer_done(SRC/last DST); bits 16/21 → the input buffer 0/1 free; the error bits → a restart/a message.
- **Formats**: IN `V4L2_PIX_FMT_H264` (AnnexB); OUT `V4L2_PIX_FMT_NV12M` (2 planes = exactly our VDPB; if the C plane turns out to be interleaved 422 — `V4L2_PIX_FMT_NV16M`; both are scanned by the L-layer: IFMT=4/IFMT=0). Tiles — no (the RP format is linear, banks only for alignment).
- **The start sequence** (from §5.4-5.5): gates → `0xC00=0x800` → wait for the status IRQ (BOOT_END, bit 11) → `0x4B8`, `0xC00=0x400`, wait for 0xC20.4==0 → the 34 words (from the stock CODECSNAP) → `0xC00=0x1000` → 0x440 (the number of banks) → the port map 0x438/0x43C → the input rings 0x490/0x494 (x2) → `0x464|0x10` → feed the VCPB.
- **The stateful semantics**: STREAMOFF → `0xC00=0x8000` (stop) + `0xC00=0x2000/0x4000` for a flush; dynamic resolution — re-read 0xD08 after every frame (the block will report it itself), a resize of the banks at restart.

**The effort**: the DT+platform+vb2+IRQ skeleton — 2-4 days; the boot sequence + the first frame (using the CODECSNAP values) — 1-2 weeks; the stateful queues/flush/dynamic resolution + the NV12M API — 3-6 weeks (part-time); V4L2-compliance + GStreamer — another week.

**The 3 riskiest spots**:
1. **Clocks/power under our boot chain**: our SAPP may not perform step 0xA4 — the block may stand without a clock; the Z50 PMU domain is unknown. Mitigation: compare the page reads before/after writing the gates (§9, step 1).
2. **The semantics of 0x438/0x43C (the port map) and of 0x490/0x494 (lo/hi vs addr/size)**: the port map is the bridges of the DDR channels A/B/C; if the EG values (from CODECSNAP) do not fit our memory — the decoder will write into foreign addresses. Mitigation: the first runs on a small frame with buffers isolated by CMA + a checksum check.
3. **The 34-word parameter block** `*(0x119E1E20)`: some of the words may be pointers into RTOS work areas (then they must be replaced with our own). Mitigation: capture the block with the probe in 3 states and compare (the constant vs pointer words).

---

## §7. Zero-copy display: what to change in our UI

Currently [CAM]: the Go UI reads Xvfb (BGRA) and with a CPU conversion writes YYUV to 0xDFC00000 = the GR0 (OSD0) scan-out; the L-layer in `lcd_sequence.txt` shows a static test picture (the banks 0xDFE00000/0xDFE80000).

The target scheme «video in MAIN, UI in GR with alpha»:
1. **The L-layer = video**: LIDT = 0x00034204 (IFMT=4 YCC420 RP8, NBT=512, LVFM=1, CACHE=3) [HYP calculation], LYSA/LCSA[i] = the addresses of the decoder CMA buffers (2-4 banks for a tear-free swap via LIBCTL.IBEN/IBSET), LISIZE/LYHGA/LCHGA to match the stream size, LRSZ0=1 (bilinear) + LRSZ1/2 M/N when the stream is >720x480; **LALP (0x20144500) = the transparency level**; BLDCTL (0x20145480) — the blend mode (already 0x2310 in the replay).
2. **GR0 = UI**: stays as is (currently YYUV; after checking `lcd-mode rgba` — RGBA8888 directly, PERF §1). The GR transparency over the video: GRALP 0x20146880 (already 0xFF) or a per-pixel RGBA alpha.
3. **The changes in the Go UI**: while the video is active — do not draw the video pixels into Xvfb at all (only the UI elements), i.e. a «transparent background» instead of black; restore the background/black when the video stops (an `FJ_Disp_Video_Disable` analogue: LALP=0). No frame conversion — the CPU is unloaded from 100% of the video path.
4. **The changes in `lcd_sequence.txt`**: add a `# video-l-layer` section: LIDT=0x00034204, LIBCTL.IBEN=1, two LYSA/LCSA for the test banks (one can use the same 0xDFE00000/0xDFE80000 — reserved-memory is already there for them in the DTS [CODE]), LALP — keep 0xFF. For debugging: a test NV12 picture in 0xDFE00000 (Y) / 0xDFE80000+0x5C000 (C).
5. **The scaler**: the L-layer LRSZ (hardware, a 5-bit M/N, bilinear) — 1080p→720x480 = M/N 3/8; 4K→720x480 = 1/6 (beyond the 5-bit precision limit in X — take crop+scale or the XH2D decim modes; but we do not need 4K for YouTube). GRRSZ — not needed (that is GR), IPU/IIP — not needed (stock used it for the general case, ours is simpler).

A note: until there is a driver, the «video layer» can be checked right now without the codec: fill an NV12 test gradient into 0xDFE00000 and switch the LIDT (reversible, one reboot) — this is also step 2 of the §9 plan.

---

## §8. What to measure in stock BEFORE writing the driver (the CODECSNAP specification, read-only)

Modeled on the NKA probe `lcdref.c` (`<workspace>\линукс\nka\lcdref.c`: the app reads registers+plans and writes `A:\LCDREFxx.BIN` with magic/version/header). We do not write code — only a specification:

**File**: `A:\CODECSNAPxx.BIN`, magic «CDSC», version 1, header: counts+state-tag+timestamp. One run = one snapshot; run it in 5 states: (S0) the stock menu, (S1) playing a 1080p MOV, (S2) playing a 4K MOV, (S3) paused, (S4) after stop (a return to the menu). Each snapshot — twice in a row (~0.5 s apart) to observe the bank swap.

**Section A: the codec page 0x24070000** (words):
- 0x404, 0x408, 0x440, 0x454, 0x464, 0x480
- 0x470, 0x474, 0x478, 0x47C, 0x490, 0x494, 0x498, 0x49C (the rings; compare S1 vs S3 — which change)
- 0x4A4, 0x4B0, 0x4B4, 0x4C4, 0x4C8, 0x4B8
- 0x4F0, 0x4FC, 0xBD0-0xBE0 (5 words), 0xC00, 0xC20, 0xC24, 0xC28 (read-only), 0xC30
- 0xD08, 0x4D4, 0xE00, 0xE04, 0xE10, 0xFC0
- the 0x438/0x43C table: for idx = 0x00..0x1F, 0x20..0x3F, 0x40..0x7F (three groups of 32) — read 0x43C at each 0x438 (if writing the index is safe [HYP: yes — a pointer register]; if not — only the current values of 0x438/0x43C).
**Section B: gates/clocks**: 0x04280074-0x0428008C (5 words + a neighbor), 0x04287000, +0x04, +0x10, 0x04281040.
**Section C: EG RAM**: 0xC1D44748..0xC1D44890 (the task/flag/ring with the indices +0x80/+0x84), the pool 0x119E1D60 (0xC0 bytes), `*(0x119E1E20)` (4 bytes) + 34 words at that pointer, and the whole 0xC1D44808 ring.
**Section D: the L-layer/DCORE LCD**: 0x20144100, 0x20144200-0x20144264, 0x20144400-0x2014440C, 0x201444A0-0x201444F4, 0x20144500, 0x20144600/04, 0x20145480/0x20145490.
**Section E (optional, a format proof)**: by the idx from 0xFC0: the bank address from the table (section C gives the addresses) → a dump of the first 64 KB of Y and 32 KB of C. A format check: Y must contain a picture of the frame (the 4:2:0 comb: the alternation of CbCr rows in the C plane).

Expectations / what this gives: (1) which of the words 0x490/0x494 are addresses (looking like 0x4xxxxxxx-0xDxxxxxxx) vs sizes; (2) the 0x438/0x43C table will give the full bridge port map; (3) the 34 parameter words; (4) the codec clock bit (comparing 0x04280088 in S0 against S1); (5) a proof of the NV12M format (section E); (6) the VDPB bank addresses and their number.

Something similar is already ready for observing stock from a PC: `<workspace>\emulator\tools\z50_usb\z50_h264_playback.py` (read-only) — the ring/indices match our findings (0xC1D44808, +0x80/+0x84) [CODE].

---

## §9. The plan of checks in increasing order (success criterion / rollback)

| # | Action | Criterion | Rollback |
|---|---|---|---|
| 0 | CODECSNAP in stock (§8), 5 states x2 | the files collected; the NV12M format confirmed by section E; the clock bit found | nothing (read-only) |
| 1 | Linux: a `devmem` read of 0x24070000 (0xC28, 0xC20, 0x464) and 0x04280078-88 before/after writing the SAPP gate values | the registers read back sensibly (not 0xFFFFFFFF/DECERR); after the gates the values change/come alive | a reboot; restore the gates to the values from pgdump r89 |
| 2 | Linux: a test NV12 picture in 0xDFE00000 (+C in 0xDFE80000), LIDT→0x00034204, LALP=0xFF over the current GR0 | the test picture on screen under the UI; the colors correct (the BT.601 matrix is already written) | restore LIDT=0x00300000, a reboot |
| 3 | A module: claim IRQ 78 (request_irq), the boot sequence (`0xC00=0x800`), wait for the status | the IRQ arrived, bit 11 (BOOT_END) visible in 0xC28; 0xC20 responds to 0xC00=0x400 | unload the module; on a hang — reboot (the stock gate values saved) |
| 4 | The first frame: a synthetic 64x64 H.264 (ffmpeg -t 1) into a CMA VCPB, 1 VDPB bank, the port map from CODECSNAP | the bit-20 event: 0xD08 = {3,3} (48x48 MB→no, 64x64=4x4MB→{4,4}); the Y-plane CRC == the reference (ffmpeg-decode) | see 3 |
| 5 | The frame queue + the bank swap + NV12M to the L-layer (step 2) at the same time: video under the UI | 30 fps visually; the LIBCTL swap without tearing | unload |
| 6 | A V4L2 stateful wrapper + v4l2-compliance; a GStreamer element like `v4l2h264dec` | compliance pass; `gst-launch-1.0 filesrc ! h264parse ! v4l2dec ! …` plays 480p | unload, the usual software path |
| 7 | The YouTube pipeline: yt-dlp → mpv (--vo=drm not needed; via v4l2) 720p H.264 + Opus audio | a smooth 24-30 fps at 720p | the 360p software path (the current status quo) |

---

## §10. What was not found (honestly)

- The sources of the closed RB_* library (RB_Cpu_Firm_Download, RB_Bridge_Set_MemoryMap_*) and the Ribery firmware binary in the SDK — **absent** (the directory `fj/movie/h264/rb` contains only include; a grep of the EG image for the strings RIBERY/RB_CODEC — 0). The usable interface pieces: RB.h/RB_nonSlice.h (structures/constants/API prototypes), h264_ribery.c (the init order).
- The PMU register of the H264 domain on the Z50 (address/bit) — not found (the Dd_PMU implementation is closed; in EG no direct PMU call is visible in the decoder path — possibly the domain is already enabled by the bootloader).
- The exact codec clock bit in the 0x04280078-0x0428008C window — not found from statics; the candidate is bit 10 of the word +0x88 [HYP].
- The concrete values of the 34-word parameter block and the VCPB/VDPB addresses in stock — absent from the image (runtime RAM), taken by CODECSNAP.
- The semantics of the fields of the 0x490/0x494 pair (lo/hi vs addr/size) — ambiguous (the QEMU model disagrees with the EG code); settled by a snapshot.
- The exact bit map of the status 0xC28 (which bits = events 0/1/3/5/6) — reconstructed from the code of 0x104D5842 only partially (bit 20 = FRAME_DECODED reliably; the rest — by the order of the calls [HYP]).
- The reason for writing 0xBD0-0xBE0 = 0x46,0x45,0x4C,0x53,0x54 («FELST») — not deciphered.
- Capture/recording and the encoder — out of the task's scope (see the parallel report).
- There is no ready V4L2 driver for a Milbeaut codec in mainline; the usable pieces: coda/rcar-vpu/hantro (the templates), vb2_dma_contig, the Documentation dev-decoder.

## Files

- The report: `<workspace>\isledovania\2026-12-04-video-playback\d1-dec-sdk\REPORT-RU.md` (this file)
- The scripts: `dis.py` (a disassembly of a range), `lit.py` (a dump of words), `scanlit.py` (a search for a 32-bit word), `scanstr.py` (a search for strings) — python `-I -B -X utf8`, arguments.
- The log: `dis_log_thumb.txt` (a disassembly of 0x102BED0A-0x102BED64, 0x102BECA4-0x102BECDE, FUN_10053884 + the literals).
- The local working copies (not carried over): `<tmp>\z50-video\d1\{eg.bin, h264_decode.c, h264_movie.c, h264_if_play.c, h264_if.h, h264_user.h, RB.h.copy, RB_nonSlice.h.copy, im_disp.h, disp.c, _jdsdisp_lch.h, fj_top.h, dd_top.h, _chiptop.h, dd_pmu.h, sdram_map_movie_play_define.h, irq-name-table.txt, INDEX.csv, nka_lcdref.c}`.

## Provenance

- `<workspace>` — the research workspace [`Z:\proshivka`](https://github.com/n510z/z50-open-gate/blob/main/collection/README.md) (not part of the repository); `<tmp>` — the workstation temporary directory `C:\tmp`.
