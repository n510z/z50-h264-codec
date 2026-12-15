# Coordinator check: every caller of the codec register helpers, using the decompile index for
# function boundaries (a whole-image Thumb scan desynchronises in data areas).
# usage: python -I -B -X utf8 xref_codec3.py <INDEX.csv> <eg.bin> <out.txt>
import sys, csv
import capstone

index, imgp, outp = sys.argv[1], sys.argv[2], sys.argv[3]
img = open(imgp, 'rb').read()
BASE = 0x10020000
WRITE = {0x102bed04, 0x102bf612}
READ = {0x102bed0a, 0x102bf616}
OTHER = {0x102bf61a, 0x102bf61e, 0x102bf628, 0x102bf62c}
md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)
rows = []
with open(index, encoding='utf-8', errors='replace') as f:
    for r in csv.DictReader(f):
        try:
            rows.append((int(r['addr'], 16), int(r['size'] or 0, 0), r['module']))
        except ValueError:
            continue
rows.sort()
res = []
for a, size, module in rows:
    if size <= 0 or a < BASE or a - BASE + size > len(img):
        continue
    ins = list(md.disasm(img[a - BASE:a - BASE + size], a | 1))
    if not ins:
        continue
    hits = []
    for k, i in enumerate(ins):
        if i.mnemonic not in ('bl', 'blx', 'b', 'b.w'):
            continue
        op = i.op_str.lstrip('#')
        try:
            t = int(op, 16) & ~1     # capstone keeps the Thumb bit in branch targets
        except ValueError:
            continue
        kind = 'W' if t in WRITE else 'R' if t in READ else 'O' if t in OTHER else None
        if kind:
            src = '?'
            for j in range(k - 1, max(-1, k - 9), -1):
                p = ins[j]
                if p.op_str.split(',')[0].strip() in ('r0', 'r0!'):
                    src = '%s %s' % (p.mnemonic, p.op_str)
                    break
            hits.append((k, i.address, kind, src))
    if hits:
        res.append((a, size, module, hits, ins))


def offkey(s):
    try:
        return int(s, 16)
    except ValueError:
        return 0


with open(outp, 'w', encoding='utf-8', newline='\n') as o:
    o.write('functions touching the codec helpers: %d\n' % len(res))
    for a, size, module, hits, ins in res:
        ws = [h for h in hits if h[2] == 'W']
        rs = [h for h in hits if h[2] == 'R']
        offs = sorted({h[3].split('#')[-1] for h in ws + rs if '#' in h[3]}, key=offkey)
        nonimm = [h for h in hits if '#' not in h[3]]
        o.write('%08x size=%-5d %-22s W=%-2d R=%-2d offsets=%s%s\n' % (
            a, size, module, len(ws), len(rs), ','.join(offs)[:150],
            ('  NON-IMMEDIATE-R0: %d' % len(nonimm)) if nonimm else ''))
        for h in nonimm[:6]:
            k = h[0]
            o.write('      call@%08x %s r0<-%s\n' % (h[1], h[2], h[3]))
            for i in ins[max(0, k - 5):k + 1]:
                o.write('          %08x %-8s %s\n' % (i.address, i.mnemonic, i.op_str))
print('functions:', len(res))
