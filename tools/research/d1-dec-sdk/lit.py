# -*- coding: utf-8 -*-
"""Dump words from firmware. Usage: lit.py <bin> <base_hex> <start_hex> <count>"""
import sys, struct
sys.stdout.reconfigure(encoding='utf-8')
bin_path, base_s, start_s, cnt_s = sys.argv[1:5]
base = int(base_s, 16); start = int(start_s, 16); cnt = int(cnt_s)
data = open(bin_path, 'rb').read()
for i in range(cnt):
    a = start + 4 * i
    off = a - base
    if off < 0 or off + 4 > len(data):
        print('0x%08x: (out of range)' % a); continue
    w = struct.unpack_from('<I', data, off)[0]
    print('0x%08x: 0x%08x' % (a, w))
