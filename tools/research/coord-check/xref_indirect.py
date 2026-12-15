# Coordinator check: functions that call the codec helpers INDIRECTLY (blx rN with the helper
# address taken from the literal pool), i.e. users the direct-call scan cannot see.
# usage: python -I -B -X utf8 xref_indirect.py <INDEX.csv> <eg.bin>
import sys, csv, struct
import capstone

index, imgp = sys.argv[1], sys.argv[2]
img = open(imgp, 'rb').read()
BASE = 0x10020000
HELP = {0x102bed04, 0x102bed05, 0x102bed0a, 0x102bed0b, 0x102bf612, 0x102bf613, 0x102bf616, 0x102bf617,
        0x102bede4, 0x102bede5, 0x102bede8, 0x102bede9}
md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)
rows = []
with open(index, encoding='utf-8', errors='replace') as f:
    for r in csv.DictReader(f):
        try:
            rows.append((int(r['addr'], 16), int(r['size'] or 0, 0), r['module']))
        except ValueError:
            continue
rows.sort()
for a, size, module in rows:
    if size <= 0 or a < BASE or a - BASE + size > len(img):
        continue
    lits = []
    for o in range(0, size + 0x80 - 3, 4):      # literal pools sit just past the function body
        w = struct.unpack_from('<I', img, a - BASE + o)[0]
        if w in HELP:
            lits.append('%08x@+%x' % (w, o))
    if not lits:
        continue
    ins = list(md.disasm(img[a - BASE:a - BASE + size], a | 1))
    blx = sum(1 for i in ins if i.mnemonic == 'blx')
    w76 = [i for i in ins if i.mnemonic in ('bl', 'blx') and i.op_str.startswith('#0x102bf6')]
    print('%08x size=%-5d %-18s blx=%-3d lits=%s' % (a, size, module, blx, ' '.join(lits)))
