# -*- coding: utf-8 -*-
"""Find 32-bit little-endian word occurrences in bin. Usage: scanlit.py <bin> <base_hex> <word_hex>"""
import sys, struct
sys.stdout.reconfigure(encoding='utf-8')
bin_path, base_s, word_s = sys.argv[1:4]
base = int(base_s, 16); word = int(word_s, 16)
pat = struct.pack('<I', word)
data = open(bin_path, 'rb').read()
i = 0
cnt = 0
while True:
    j = data.find(pat, i)
    if j < 0:
        break
    print('0x%08x' % (base + j))
    cnt += 1
    i = j + 1
    if cnt > 100:
        break
