# tools/research — рабочие скрипты серии video-playback 2026-12-04

[English version](README.md)

Вспомогательные скрипты серии исследований video-playback от 2026-12-04 по декодеру и вендорским решениям: сверка кросс-ссылок и сборка сводного отчёта серии ([`coord-check/`](coord-check/)) и набор простых помощников разбора образа прошивки для изучения декодерного SDK ([`d1-dec-sdk/`](d1-dec-sdk/)). Итоги серии описаны в документах и evidence репозитория — см. карту в [`../README.ru.md`](../README.ru.md) (`docs/decoder-protocol`, `docs/vendor-survey`, [`evidence/`](../../evidence/)).

## Файлы

Опись-источник: `FILES.tsv` (путь | байты | дата | первый комментарий | нестандартные импорты | флаги), сгенерирована механически.

| Файл | Байты | Что делает (по первому комментарию) |
|---|---|---|
| [`coord-check/assemble_video.py`](coord-check/assemble_video.py) | 1 777 | собирает сводный отчёт серии: заголовок + отчёты четырёх под-исследований дословно |
| [`coord-check/xref_indirect.py`](coord-check/xref_indirect.py) | 1 534 | сверка: функции, вызывающие хелперы кодека косвенно (`blx rN` через регистр) |
| [`d1-dec-sdk/dis.py`](d1-dec-sdk/dis.py) | 645 | дизассемблирует диапазон `z50-eg-stock.bin` (база, начало, конец, режим arm/thumb) |
| [`d1-dec-sdk/lit.py`](d1-dec-sdk/lit.py) | 557 | выгружает слова из образа прошивки (база, начало, количество) |
| [`d1-dec-sdk/scanlit.py`](d1-dec-sdk/scanlit.py) | 512 | ищет вхождения 32-битного слова (little-endian) в образе |
| [`d1-dec-sdk/scanstr.py`](d1-dec-sdk/scanstr.py) | 576 | ищет ASCII-строки в образе по шаблону |

## Как запускать

- Зависимость: `capstone` (`xref_indirect.py`, `dis.py`); остальные скрипты — только стандартная библиотека Python.
- Примеры вызова из первых комментариев: `python -I -B -X utf8 assemble_video.py <head.md> <out.md> <base dir>`; `python -I dis.py <bin> <base_hex> <start_hex> <end_hex> <mode arm/thumb>`; `python -I lit.py <bin> <base_hex> <start_hex> <count>`; `python -I scanlit.py <bin> <base_hex> <word_hex>`; `python -I scanstr.py <bin> <base_hex> <pattern>`.
- Зашитых путей рабочей машины нет (0 скриптов с `USERPATH`): образ и пути передаются аргументами командной строки.
- 1 скрипт (`dis.py`) по умолчанию рассчитан на образ `z50-eg-stock.bin` (флаг `FWREF`): сам образ в репозиторий не входит и не войдёт.

## Статус

Исторические исследовательские скрипты серии 2026-12-04, сохранённые как запись того, как были получены результаты серии; они не сопровождаются.

## Первоисточники

Рабочие папки серии video-playback от 2026-12-04 — см. раздел «Первоисточники» в [`../README.ru.md`](../README.ru.md).
Даты файлов по `FILES.tsv`: 2026-12-04.
