# -*- coding: utf-8 -*-
"""Scan ASCII strings in bin. Usage: scanstr.py <bin> <base_hex> <pattern>"""
import sys
sys.stdout.reconfigure(encoding='utf-8')
bin_path, base_s, pat = sys.argv[1:4]
base = int(base_s, 16)
data = open(bin_path, 'rb').read()
p = pat.encode('ascii')
i = 0
cnt = 0
while cnt < 60:
    j = data.find(p, i)
    if j < 0:
        break
    # print context
    s = max(0, j - 24); e = min(len(data), j + len(p) + 32)
    ctx = ''.join(chr(c) if 32 <= c < 127 else '.' for c in data[s:e])
    print('0x%08x: %s' % (base + j, ctx))
    i = j + 1
    cnt += 1
