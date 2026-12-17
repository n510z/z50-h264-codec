# H.264 кодек Nikon Z50 (EXPEED 6): протокол энкодера и декодера

[English version](README.md)

<!-- quick-start -->
**RU**  Модель видеокодера Nikon Z50 показывает, как драйвер подаёт кадры, ждёт ответа и сбрасывает счётчики. Здесь можно воспроизвести четыре сценария обмена без видеокамеры.

**EN**  The Nikon Z50 video encoder model shows how the driver submits frames, waits for responses and resets counters. Replay four scenarios without a camera.

## Проверка на ПК · Check on your PC

| Русский | English |
|---|---|
| Нужен Python 3.12 x64. Оставьте около 3 ГБ свободной памяти. Внешние библиотеки не нужны. | Use 64-bit Python 3.12 with about 3 GB of free RAM. No third-party packages required. |
| `H264-MODEL-PASS` означает, что воспроизведены три ожидаемых зависания опроса, остановка и сброс GOP. MOV не создаётся. | `H264-MODEL-PASS` confirms three expected polling stalls, stop status and GOP reset. This simulation produces no MOV file. |

**Code → Download ZIP** · Распакуйте проект и откройте PowerShell в папке с [reproduce.py](reproduce.py). / Extract the project and open PowerShell in the folder containing [reproduce.py](reproduce.py).

```powershell
py -3.12 -B -X utf8 reproduce.py
```

**RU** · [Модель](docs/emulation-model.ru.md) · [Протокол](docs/encoder-protocol.ru.md) · [Инструменты](tools/README.ru.md)

**EN** · [Model](docs/emulation-model.md) · [Protocol](docs/encoder-protocol.md) · [Tools](tools/README.md)

[Опыты по теме / Related tests (reports in Russian)](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/isledovania/2026-12-04-video-playback/README.ru.md) · [Все 12 серий / All 12 series](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/isledovania/README.ru.md)

<!-- /quick-start -->

> **Уточнение к раннему отчёту.** 2,1 кадр/с — результат раннего аппаратного теста 6–7 декабря. После настройки тактов время от подачи до готовности кадра в двух сериях по 8 кадров соответствует 42,1 кадр/с без вывода. На камере под Linux плеер z50play4k вывел 117 кадров 4K за 5,488 с (21,3 кадр/с) в короткой пробе и 404 за 22,795 с (17,7 кадр/с) за полный проход того же MOV. [Замеры и логи](https://github.com/n510z/z50-linux/blob/main/docs/dec2026/4K-PLAYBACK.ru.md)

> **[Поддержать проект](https://donatr.ee/zondst/)** · Разработка заняла почти два месяца. Ваша поддержка поможет продолжить исследования Nikon Z50, тестировать новые функции на камере и выпускать обновления.

Реверс-инжиниринг аппаратного видеокодека блока **0x24070000** в Nikon Z50 (EXPEED 6 = Socionext
Milbeaut M-10V/SC2000A, 2×Cortex-A7, штатная прошивка C 2.60 на базе T-Kernel): регистры энкодера
и декодера, прерывания, формат выходных кадров NV12M, путь кадра на дисплей без копирования,
публичная QEMU-модель энкодера, которая совпадает с драйвером прошивки, и план Linux-драйвера
декодера (V4L2 stateful).

> ⚠️ **Безопасность.** Всё, что здесь описано, получено чтением образа прошивки, декомпиляцией и
> замерами на живой камере через штатную USB-диагностику. **Из штатной среды камеры записи в регистры кодека не делались,
> и без CODECSNAP-снимка делать их нельзя.** Под Linux с 2026-12-06 работает тестовый драйвер
> (репозиторий z50-linux), который выполняет полную последовательность питания, тактов, сброса
> и сеанса — см. ниже. Любые эксперименты — только через
> RAM, откат = выключить камеру. См. [docs/risks-and-safety.ru.md](docs/risks-and-safety.ru.md).

## Статус и легенда

**Статус:** протоколы энкодера и декодера сняты из статики и подтверждены замерами на живой
камере (STAGE11: реальная запись 4K30) и на хост-стенде; драйвер V4L2 и приложение
CODECSNAP ещё **не написаны** (PLANNED); из штатной среды на камере выполнялись только чтения
через штатную USB-диагностику. С 2026-12-06 под Linux тестовый драйвер доводки (z50-linux)
поднимает питание, такты и сброс кодека, загружает таблицу параметров и декодирует кадры:
2026-12-07 на камере получены восемь кадров 3840×2160 подряд (≈2,1 кадра/с против 29,97 у
штатной прошивки) — [z50-linux: h264-decoder-on-camera](https://github.com/n510z/z50-linux/blob/main/docs/h264-decoder-on-camera.ru.md).

| Тег | Значение |
|---|---|
| `[CAM]` | подтверждено на физической камере (логи, файлы, фото) |
| `[UNI]` | исполнено на хост-стенде / в Unicorn |
| `[STATIC]` | выведено из байтов образа / дизассемблирования / декомпиляции — без запуска |
| `[HYP]` | гипотеза, не проверено |
| `[EST]` | оценка (трудозатраты, производительность) |
| `[PLANNED]` | запланировано, не выполнено |
| `[SDK]` | вендорские SDK-исходники (путь:строка) |
| `[CODE]` | прочитано в коде/файле внешнего репозитория |
| `[W]` | веб-источник |
| `[V]` | перепроверено при сводной проверке |
| `[QEMU]` | исполнено настоящим кодом прошивки в QEMU |
| `[WEB]` | открытый веб-источник (URL) |

## Содержание

| Документ | О чём |
|---|---|
| [docs/encoder-protocol.ru.md](docs/encoder-protocol.ru.md) | **Энкодер**: драйвер записи C 2.60 — функции, регистры, IRQ 110, семантика опроса «ждать сброса», формат записи NAL, бюджет ~1,28–1,31 млн макроблоков/с, живая запись 4K30 (STAGE11) |
| [docs/decoder-protocol.ru.md](docs/decoder-protocol.ru.md) | **Декодер**: stateful-протокол, AnnexB на входе, NV12M на выходе, 43 функции доступа, IRQ = SPI 78, отсутствие загрузки микропрограммы, регистры L-слоя |
| [docs/display-video-path.ru.md](docs/display-video-path.ru.md) | **Путь кадра на экран**: видео-слой дисплея (LCH 0x20144000), zero-copy, что менять в нашем UI, кросс-ссылки на z50-linux |
| [docs/emulation-model.ru.md](docs/emulation-model.ru.md) | **Эмуляция**: модель abaeyens [`expeed6_h264.c`](model/expeed6_h264.c) + 3 обязательные правки, хост-стенд, qemu-bench (настоящий энкодер), WonderLantern EXPEED 7 |
| [docs/vendor-survey.ru.md](docs/vendor-survey.ru.md) | В просмотренных исходниках готового Linux-драйвера не нашли. |
| [docs/codec-snap.ru.md](docs/codec-snap.ru.md) | **CODECSNAP**: обязательный read-only снимок кодека в стоке перед записью драйвера — спецификация секций A–E |
| [docs/roadmap.ru.md](docs/roadmap.ru.md) | **Дорожная карта**: шаги 0–8 до «YouTube на камере», стратегия браузер-нет/клиент-да, звук — отдельный драйвер |
| [docs/risks-and-safety.ru.md](docs/risks-and-safety.ru.md) | **Риски и безопасность**: 3 главных риска драйвера, правила работы с кодеком на живой камере |
| [docs/archive/](docs/archive/README.ru.md) | архив исходных отчётов исследований: дословные русские оригиналы и полные английские переводы (адреса, журналы экспериментов, пробы) |

## Файлы

```
model/    expeed6_h264.c        — QEMU-модель энкодера abaeyens (GPL-2.0-or-later, автор Arne Baeyens),
                                  протокол совпадает с драйвером Z50 (копия, заголовок не менялся)
tools/    bench_z50.py          — хост-стенд: Python-порт модели + последовательность драйвера Z50
          h264_port.c           — C-порт той же модели (не собран, выписка для интеграции)
          z50_h264_playback.py  — USB-наблюдатель кольца прерываний H.264 при штатном воспроизведении
          xref_codec3.py/.txt   — скрипт и результат: все 43 функции прошивки, трогающие кодек
          stage11_sps.py + stage11-sps.json — разбор SPS реальной 4K-записи камеры
          (сверка маркеров HEVC/Wave5 — канонический инструмент в репозитории z50-firmware-re,
          tools/container/)
fixture/  uhd-ipb.mp4 + sha256.json — тестовый клип 4K (I/B/P) с SHA-256 плоскостей Y/CbCr каждого
                                  кадра — эталон для проверки аппаратного декодирования
evidence/ bench_run.txt         — журнал прогона хост-стенда (1080p и 4K, байтово воспроизводим)
```

## Главное коротко

- **Один блок на всё**: 0x24070000 (4 КБ регистров) — и энкодер, и декодер. Энкодер включается
  регистром 0x454, декодер — 0x464. Прерывание общее: **GIC INTID 110 = SPI 78**
  → в device tree `interrupts = <0 78 4>;` [STATIC].
- **Энкодер** ([запись видео](docs/encoder-protocol.ru.md)): прошивка сериализует ~89 параметров,
  подаёт кадры через окна дескрипторов 0x438/0x43C, забирает NAL из колец 0x4B0/0x4B4
  (запись 8 байт: `{addr32, len24, byte7 = type<<3 | len>>24}` — [STATIC] по дизассемблеру).
  Реальная запись: 3840×2160 29.97p H.264 High@5.1, 8 бит 4:2:0, ~125 Мбит/с контейнера (STAGE11)
  [CAM].
- **Опросы — «ждать сброса», а не установки**: все три цикла драйвера ждут, пока занятой бит
  **сам снизится** (0xC20 бит 4, 0xFC0 бит 7, бит 0 банка) [STATIC]. Распространённая ошибка «там
  два вечных цикла, надо ставить биты» — опровергнута при сводной проверке по декомпиляции.
  Модель, отвечающая нулём, проходит все опросы; единственная настоящая точка блокировки —
  ожидание события, если модель не поднимает прерывание [STATIC], проверено на стенде [UNI].
- **Декодер** ([воспроизведение](docs/decoder-protocol.ru.md)): stateful — блок сам парсит
  SPS/PPS/срезы и держит опорные кадры; CPU подаёт по кадру AnnexB. Выход — YCbCr 4:2:0 8 бит,
  две плоскости (NV12M-эквивалент), ширина выровнена на 128, строки на 32. Если кадр равен
  экрану — дисплей сканирует банк кодека напрямую (**zero-copy**).
- **Микропрограмму в кодек никто не грузит**: база 0x24070000 встречается в образе ровно один
  раз; 43 функции-потребителя перечислены в [`tools/xref_codec3.txt`](tools/xref_codec3.txt); в кодек пишутся 34
  16-битных параметра, не программа [STATIC]. Это резко упрощает Linux-драйвер.
- В [изученных деревьях](docs/vendor-survey.ru.md) на 4 декабря готовый драйвер кодека не нашли. Последующие [тесты своего драйвера и плеера](https://github.com/n510z/z50-linux/blob/main/docs/dec2026/4K-PLAYBACK.ru.md) прошли на камере.
- **QEMU-модель энкодера готова** и совпадает с драйвером по протоколу (IRQ 110, статус/ACK,
  банки, кольца NAL): [model/expeed6_h264.c](model/expeed6_h264.c) (GPL-2.0-or-later, © Arne
  Baeyens, Z6II). Для переноса к нам обязательны 3 правки
  ([docs/emulation-model.ru.md](docs/emulation-model.ru.md)). Настоящего кодирования в ней нет
  (IDR = I_PCM-копия кадра); настоящий энкодер без библиотек есть в OpenIPC/qemu-bench.
- **YouTube** остаётся [предложением](docs/roadmap.ru.md). Тесты локальных файлов не подтверждают потоковое воспроизведение.

## Родственные репозитории

- [z50-open-gate](https://github.com/n510z/z50-open-gate/blob/main/README.ru.md) — открытые режимы съёмки и бюджет макроблоков энкодера;
- [z50-linux](https://github.com/n510z/z50-linux/blob/main/README.ru.md) — ядро, initramfs, Go-UI и видео-слой (команда `lcd-mode rgba`);
- [z50-qemu-emulator](https://github.com/n510z/z50-qemu-emulator/blob/main/README.ru.md) — наш эмулятор (кодек пока readback-only);
- [z50-sapp](https://github.com/n510z/z50-sapp/blob/main/README.ru.md) — сервисная прошивка SAPP и спасение кирпичей;
- [z50-firmware-re](https://github.com/n510z/z50-firmware-re/blob/main/README.ru.md) — декомпиляция, индексы, инструменты (включая сверку кодек-маркеров);
- [z50-ghidra](https://github.com/n510z/z50-firmware-re/blob/main/z50-ghidra/README.ru.md) — Ghidra-проекты, зависимости и методика поиска;
- [z50-apps-menu](https://github.com/n510z/z50-apps-menu/blob/main/README.ru.md) — движок меню камеры и запуск приложений с SD-карты;
- [z50-cpu-perf](https://github.com/n510z/z50-cpu-perf/blob/main/README.ru.md) — CPU и производительность (бюджеты ядер для видео);
- [nikon-research-landscape](https://github.com/n510z/z50-open-gate/blob/main/collection/nikon-research-landscape/README.ru.md) — внешний ландшафт и локальные копии внешних репозиториев.
- [z50-firmware-reconstruction](https://github.com/n510z/z50-firmware-reconstruction/blob/main/README.ru.md) — реконструкция модуля EG на читаемом C по проверенным контрактам, карта символов с классами доказательности, образ EG-RECON с самотестами

## Благодарности

Модель энкодера — Arne Baeyens (`abaeyens/qemu-expeed`); архитектура «кодек на хосте» —
WonderLantern z8/z9/zr-qemu; шаблоны V4L2-драйвера — mainline `coda`, `rcar-vpu`, `hantro`;
fbdev-шаблон `disp8m-fb.c` (Ricoh/Socionext). Настоящий энкодер для будущего шага —
OpenIPC/qemu-bench.

## Лицензия и права

Репозиторий публикуется под свободной лицензией **GNU GPL v3.0 или новее**
(`GPL-3.0-or-later`); текст лицензии — файл [LICENSE](LICENSE) в корне репозитория.
Лицензия покрывает собственные материалы: документацию, таблицы-доказательства,
стенды и собственные инструменты. Файлы без собственного SPDX-заголовка покрыты
лицензией репозитория.

Файлы, несущие другую лицензию, сохраняют её и не переквалифицируются:

| Файлы | Лицензия | Происхождение |
| --- | --- | --- |
| [`model/expeed6_h264.c`](model/expeed6_h264.c) (заголовок сохранён) | GPL-2.0-or-later | © 2026 Arne Baeyens, `abaeyens/qemu-expeed` |
| [`tools/h264_port.c`](tools/h264_port.c) — производная от той же модели | GPL-2.0-or-later | `abaeyens/qemu-expeed` |

Остальные сторонние части сохраняют свои лицензии (перечислены выше, ссылки в
соответствующих документах). Прошивка Nikon в репозиторий не входит.

При повторном использовании материалов необходимо указывать этот репозиторий,
а также оригинальные репозитории и проекты, перечисленные в разделе «Благодарности».

## Первоисточники

workspace: [`isledovania/2026-12-04-video-playback`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/isledovania/2026-12-04-video-playback/README.ru.md) (итоги серий video-playback и
emulator-sources, части 0–6 и I–IV); [`Z:\proshivka\zf-research\STAGE11-RECORDING-HARDWARE-RU.md`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/zf-research/STAGE11-RECORDING-HARDWARE-RU.md)
(STAGE11); Z:\proshivka\линукс\out\h264-stock-trace\uhd-fixture\ (фиксчер); декомпиляция и
дизассемблирование образа z50-eg-stock.bin (SHA-256 `57e834fa…d30fc1`).
