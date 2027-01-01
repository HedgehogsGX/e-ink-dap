"""Tessellate the existing Blender bench for the real-time assembly renderer."""
from pathlib import Path
from collections import defaultdict
import json
import struct
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bench as b

# A plug's local origin is the bottom of the black housing. The pin goes
# into the socket in the -Z direction. Leave a short length of bare metal
# visible before contact, even at the tightest framing.
b.group('Plug')
b.box(0, 0, 5.9, 2.26, 2.26, 11.8, b.black, .13)
b.box(0, 0, -2.84, .61, .61, 5.86, b.gold, .083)
b.box(0, 0, 1.2, 2.31, 2.31, .42, b.carbon, .04)
b.disk(0, 0, 11.78, 1.04, .23, b.dark)
for side in (-1, 1):
    b.box(side*1.12, 0, 6.25, .045, .91, 1.48, b.nickel, .018)
    b.box(0, side*1.12, 6.25, .91, .045, 1.48, b.nickel, .018)
b.group('Collar')
b.box(0, 0, 10.35, 2.33, 2.33, 1.85, b.white, .11)
b.group('USB cable')
b.box(0, 4, 0, 7.42, 8, 2.33, b.silver, .42)
b.box(0, 16, 0, 10.2, 18, 5, b.ivory, .95)
b.box(0, 26, 0, 6, 7, 4.1, b.ceramic, .85)
b.line([(0,28,0),(0,37,0),(-4,61,-2),(-16,95,-3),(-11,155,-3)], b.white, 1.68)
b.group('Screen pulse')
b.box(-2.64, 0, 1.72, 81.54, 47.04, .032, b.black)
for i in range(1, 5):
    b.group('Count'+str(i))
    b.txt(-34.5, -6.58, .03, 'partial '+str(i), 3.39, b.black, f=b.mono, align='LEFT')

bpy.context.view_layer.update()
graph=bpy.context.evaluated_depsgraph_get()
parts=defaultdict(list)
for name, group in b.groups.items():
    if name in ('Power','Jumpers','Touch ribbon'):
        continue
    for obj in group.children:
        part=name
        if name=='FTS02':
            if obj.name.startswith('Latch') and abs(obj.location.y-10.55)<.1:
                part='P5 latch'
            elif obj.name.startswith('Latch') and abs(obj.location.y+18)<.1:
                part='P7 latch'
            elif abs(obj.location.y+26.55)<.01 and abs(obj.location.x+7.93)<.01:
                part='P3 slider'
        if name=='Ink' and obj.name.startswith('partial'):
            part='Count5'
        if name=='Stand' and obj.name.startswith('Paper'):
            part='Paper'
        # Original mesh data, evaluated with the same bevels as the stills.
        src=obj.evaluated_get(graph)
        me=src.to_mesh()
        me.calc_loop_triangles()
        m=np.array(obj.matrix_basis, dtype='f')
        idx=np.empty(len(me.loop_triangles)*3, dtype='i')
        me.loop_triangles.foreach_get('loops', idx)
        v=np.empty(len(me.loops),dtype='i')
        me.loops.foreach_get('vertex_index',v)
        pos=np.empty(len(me.vertices)*3,dtype='f')
        me.vertices.foreach_get('co',pos)
        norm=np.empty(len(me.loops)*3,dtype='f')
        me.corner_normals.foreach_get('vector',norm)
        a=np.empty((len(idx),8),dtype='f')
        a[:,:3]=np.einsum('ij,kj->ik',pos.reshape(-1,3)[v[idx]],m[:3,:3])+m[:3,3]
        a[:,3:6]=np.einsum('ij,jk->ik',norm.reshape(-1,3)[idx],np.linalg.inv(m[:3,:3]))
        assert np.isfinite(a[:,:6]).all(), obj.name
        mat=obj.data.materials[0]
        a.view('uint32')[:,6]=int(mat.name[:6],16)
        bs=mat.node_tree.nodes.get('Principled BSDF')
        a[:,7]=bs.inputs['Metallic'].default_value
        parts[part].append(a)
        src.to_mesh_clear()
assert {'P5 latch','P7 latch','P3 slider','Count5','Plug','Paper'} <= set(parts)
with (b.out/'bench.mesh').open('wb') as f:
    for name, arrays in parts.items():
        a=np.concatenate(arrays)
        f.write(struct.pack('<32sI',name.encode(),len(a)))
        f.write(a.tobytes())
        print(name,len(a)//3,'triangles')

def terminal(tag):
    return [*b.hole(tag),10.2]

for w in b.D['wires']:
    w['a']=[*b.socket(w['n']),-9.49]
    w['b']=terminal(w['end'])
for i,(name,tag,dest,color) in enumerate([('3V3','R22','+5','#d0312f'),('G','L1','-5','#222832')]):
    b.D['wires'].insert(i,dict(id=['Red','Black'][i],label=name,end=dest,color=color,
                               a=terminal(tag),b=terminal(dest),source=tag))
(b.out/'layout.json').write_text(json.dumps(b.D,indent=2))
