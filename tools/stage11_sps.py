"""Parse the measured file's AVC SPS prefix independently of decoder pixel-format labels."""
from pathlib import Path
import json
R=Path(__file__).resolve().parent
j=json.loads((R/'stage11-movie-analysis.json').read_text())
avcc=bytes.fromhex(j['extradata'])
assert avcc[0]==1 and (avcc[5]&31)==1
n=int.from_bytes(avcc[6:8],'big');nal=avcc[8:8+n]
assert nal[0]&31==7
rbsp=bytearray();zeros=0
for v in nal[1:]:
 if zeros==2 and v==3: zeros=0;continue
 rbsp.append(v);zeros=zeros+1 if v==0 else 0
bits=''.join(f'{v:08b}' for v in rbsp);pos=0
def u(n):
 global pos
 v=int(bits[pos:pos+n],2);pos+=n;return v
def ue():
 z=0
 while u(1)==0:z+=1
 return (1<<z)-1+(u(z) if z else 0)
out=dict(profile_idc=u(8),constraint_flags=u(8),level_idc=u(8),sps_id=ue())
assert out['profile_idc']==100
out['chroma_format_idc']=ue()
if out['chroma_format_idc']==3:out['separate_colour_plane_flag']=u(1)
out['bit_depth_luma']=8+ue();out['bit_depth_chroma']=8+ue()
assert out['chroma_format_idc']==1 and out['bit_depth_luma']==out['bit_depth_chroma']==8
(R/'stage11-sps.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
