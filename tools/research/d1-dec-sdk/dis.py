# -*- coding: utf-8 -*-
"""Disassemble range of z50-eg-stock.bin. Usage: dis.py <bin> <base_hex> <start_hex> <end_hex> <mode arm|thumb>"""
import sys
sys.stdout.reconfigure(encoding='utf-8')
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB

bin_path, base_s, start_s, end_s, mode = sys.argv[1:6]
base = int(base_s, 16); start = int(start_s, 16); end = int(end_s, 16)
data = open(bin_path, 'rb').read()
code = data[start - base: end - base]
md = Cs(CS_ARCH_ARM, CS_MODE_THUMB if mode == 'thumb' else CS_MODE_ARM)
md.detail = False
for i in md.disasm(code, start):
    print('0x%08x:  %-8s %s' % (i.address, i.mnemonic, i.op_str))
