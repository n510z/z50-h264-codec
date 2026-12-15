# Coordinator: assemble the video round report = head + four agent reports verbatim.
# usage: python -I -B -X utf8 assemble_video.py <head.md> <out.md> <base dir>
import sys, os
head, out, base = sys.argv[1], sys.argv[2], sys.argv[3]
parts = [
    ('I', 'Протокол декодера H.264 и проект драйвера (агент D1) - дословно', 'd1-dec-sdk/REPORT-RU.md'),
    ('II', 'Linux на Milbeaut: GoPro, Ricoh, BSP Socionext (агент D2) - дословно', 'd2-vendor-linux/REPORT-RU.md'),
    ('III', 'Sony, Nikon новее, Hasselblad, Leica и остальные (агент D3) - дословно', 'd3-sony-others/REPORT-RU.md'),
    ('IV', 'Пользовательский стек, YouTube, звук, концепция видеокарты (агент D4) - дословно', 'd4-userspace/REPORT-RU.md'),
]
if os.path.exists(out):
    raise SystemExit('output exists, not overwriting: ' + out)
text = open(head, encoding='utf-8').read().rstrip('\n') + '\n'
for num, title, rel in parts:
    body = open(os.path.join(base, rel), encoding='utf-8').read().rstrip('\n')
    text += '\n\n---\n\n# Часть %s. %s\n\n<!-- источник: 2026-12-04-video-playback/%s; правки координатора - в Частях 0-6, здесь текст не менялся (кроме снятия двух китайских цитат в Части II) -->\n\n' % (num, title, rel)
    text += body + '\n'
with open(out, 'w', encoding='utf-8', newline='\n') as f:
    f.write(text)
bad = sorted({c for c in text if (0x2E80 <= ord(c) <= 0x9FFF) or (0xF900 <= ord(c) <= 0xFAFF) or (0xFF00 <= ord(c) <= 0xFFEF) or (0xAC00 <= ord(c) <= 0xD7AF)})
print('written', out, 'chars', len(text), 'lines', text.count('\n'), 'cjk', bad or 'none')
