# tools/ — скрипты анализа и проверки кодека

[English version](README.md)

Скрипты, сопровождающие исследование кодека в этом репозитории: хост-стенд, проигрывающий
регистровую последовательность драйвера Z50 через портированную модель энкодера; USB-наблюдатель
кольца прерываний кодека при штатном воспроизведении; построитель кросс-ссылок прошивки; разбор
SPS реальной камерной записи.

| Файл | Назначение | Запуск | Зависимости |
|---|---|---|---|
| [`bench_z50.py`](bench_z50.py) | хост-стенд: Python-порт модели энкодера abaeyens 1:1 + последовательность драйвера Z50 (init → старт → кадры → стоп); результат — [`../evidence/bench_run.txt`](../evidence/bench_run.txt) | `python -I -B bench_z50.py` | стандартная библиотека Python |
| [`h264_port.c`](h264_port.c) | C-порт той же модели без зависимостей QEMU (не собирался; выписка для будущей интеграции) | — | нет (компилятор C при сборке) |
| [`z50_h264_playback.py`](z50_h264_playback.py) | наблюдает очередь прерываний H.264 (0xC1D44808 + индексы) при штатном воспроизведении фильма по USB-диагностике; перед чтением сверяет сигнатуры драйвера | `python -I -B z50_h264_playback.py --help` | стандартная библиотека Python; живая камера по штатному USB |
| [`stage11_sps.py`](stage11_sps.py) | разбирает AVC SPS записи STAGE11 независимо от меток пиксельного формата декодера; результат — [`stage11-sps.json`](stage11-sps.json) | `python -I stage11_sps.py` | стандартная библиотека Python; вход только из рабочей области (не входит): `stage11-movie-analysis.json` рядом со скриптом |
| [`xref_codec3.py`](xref_codec3.py) | перечисляет всех вызывающих хелперы регистров кодека (43 функции; результат — [`xref_codec3.txt`](xref_codec3.txt)) | `python -I -B -X utf8 xref_codec3.py <INDEX.csv> <eg.bin> <out.txt>` | зависимости только из рабочей области (не входят): пакет `capstone`, CSV-индекс декомпиляции и образ прошивки `eg.bin` (не публикуется) |

Родственные файлы в других папках репозитория: [`model/expeed6_h264.c`](../model/expeed6_h264.c)
(портированная модель), [`fixture/`](../fixture/README.ru.md) (фиксчер проверки декодирования).
Инструмент сверки маркеров HEVC/Wave5 канонически живёт в репозитории
[z50-firmware-re](https://github.com/n510z/z50-firmware-re/blob/main/README.ru.md)
([tools/container/compare_codec_markers.py](https://github.com/n510z/z50-firmware-re/blob/main/tools/container/compare_codec_markers.py)
+ [codec-marker-comparison.json](https://github.com/n510z/z50-firmware-re/blob/main/tools/container/codec-marker-comparison.json)).

## research/ — рабочие скрипты серии 2026-12-04

Подпапка [`research/`](research/README.ru.md) — вспомогательные скрипты серии исследований video-playback от 2026-12-04: сверка косвенных вызовов хелперов кодека ([`coord-check/xref_indirect.py`](research/coord-check/xref_indirect.py)), сборка сводного отчёта серии ([`coord-check/assemble_video.py`](research/coord-check/assemble_video.py)) и помощники разбора образа прошивки, использованные при изучении декодерного SDK (`d1-dec-sdk/`: дизассемблер диапазона, выгрузка слов, поиск 32-битных слов и ASCII-строк). Зависимость `capstone`; образ прошивки передаётся аргументом командной строки и не публикуется. Полная таблица файлов и вызовы — в [research/README.ru.md](research/README.ru.md).

## Первоисточники

workspace: [`линукс/out/h264-stock-trace`](https://github.com/n510z/z50-linux/tree/main/out/h264-stock-trace) и серия исследований video-playback
2026-12-04 (скрипты написаны 2026-11…2026-12); выложенные результаты (`xref_codec3.txt`,
`stage11-sps.json`, `bench_run.txt`) получены из рабочих копий образа прошивки и записи STAGE11,
которые здесь не публикуются.
