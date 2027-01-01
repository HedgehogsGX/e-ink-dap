"""Illustrative bench assembly in millimetres. Run via build.py --render.
The pin positions and hole pitch are functional. Loose leads, component
packages and supports are visual approximations, not manufacturing geometry.
"""
import bpy
import math
from mathutils import Vector, Euler
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import layout

out=Path(sys.argv[sys.argv.index('--')+1])
out.mkdir(exist_ok=True,parents=True)
D=layout()
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.render.engine='CYCLES'
sc.cycles.samples=12
sc.cycles.use_denoising=True
sc.cycles.max_bounces=5
sc.cycles.diffuse_bounces=2
sc.cycles.glossy_bounces=2
sc.render.image_settings.file_format='JPEG'
sc.render.image_settings.quality=94
sc.render.resolution_percentage=100
sc.view_settings.view_transform='AgX'
sc.view_settings.look='AgX - Medium High Contrast'
sc.world=bpy.data.worlds.new('Daylight')
sc.world.use_nodes=True
sc.world.node_tree.nodes.get('Background').inputs[0].default_value=(.76,.83,1,1)
sc.world.node_tree.nodes.get('Background').inputs[1].default_value=.54
cam=bpy.data.cameras.new('Lens')
camera=bpy.data.objects.new('Bench view',cam)
sc.collection.objects.link(camera)
sc.camera=camera
cam.type='ORTHO'
cam.clip_end=2500
sc.unit_settings.system='METRIC'
sc.unit_settings.scale_length=.001

def rgb(s):
    return [((int(s[k:k+2],16)/255+.055)/1.055)**2.4 for k in (0,2,4)]+[1]
def mat(s,gloss=.48,metal=0):
    m=bpy.data.materials.get(s)
    if m: return m
    m=bpy.data.materials.new(s)
    m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=rgb(s)
    p.inputs['Roughness'].default_value=gloss
    p.inputs['Metallic'].default_value=metal
    m.diffuse_color=rgb(s)
    return m
ivory=mat('faf9f1')
ceramic=mat('e9e8db')
white=mat('fffcf0')
silver=mat('c9cbd0',.3,.72)
nickel=mat('999d9e',.35,.78)
gold=mat('e2ac47',.28,.62)
black=mat('191c23')
carbon=mat('282a2e')
dark=mat('343943')
blue=mat('0b408b',.36)
navy=mat('062d6b')
green=mat('152323')
orange=mat('d47a21',.32)
red=mat('cf2d31')
sky=mat('1a67b1')
groups={}
mesh_cache={}
def group(s,loc=(0,0,0)):
    global parent
    parent=bpy.data.objects.new(s,None)
    sc.collection.objects.link(parent)
    parent.location=loc
    groups[s]=parent
    return parent

def obj(name,data,loc,c,b=0):
    o=bpy.data.objects.new(name,data)
    sc.collection.objects.link(o)
    o.location=loc
    o.parent=parent
    if not o.data.materials: o.data.materials.append(c)
    if b:
        be=o.modifiers.new('Edge','BEVEL')
        be.width=b
        be.segments=3
        be.harden_normals=True
    return o
def mesh(verts,faces,key=None):
    if key is not None and key in mesh_cache: return mesh_cache[key]
    me=bpy.data.meshes.new('Part')
    me.from_pydata(verts,[],faces)
    if key is not None: mesh_cache[key]=me
    return me
def box(x,y,z,w,h,t,c,b=.0,n='Component'):
    a=w*.5
    d=h*.5
    e=t*.5
    v=[(i,j,k) for k in (-e,e) for i,j in ((-a,-d),(a,-d),(a,d),(-a,d))]
    f=[(3,2,1,0),(4,5,6,7)]+[(i,(i+1)%4,4+(i+1)%4,4+i) for i in range(4)]
    return obj(n,mesh(v,f,(w,h,t,c.name)),(x,y,z),c,b)
def disk(x,y,z,r,h,c,n=24):
    v=[(math.cos(i*math.tau/n)*r,math.sin(i*math.tau/n)*r,k) for k in (-h/2,h/2) for i in range(n)]
    f=[list(reversed(range(n))),list(range(n,2*n))]+[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]
    return obj('Pad',mesh(v,f,('pad',r,h,n,c.name)),(x,y,z),c)
def line(points,c,r=.35,curve=True,n='Lead'):
    data=bpy.data.curves.new(n,'CURVE')
    data.dimensions='3D'
    data.resolution_u=18
    data.bevel_depth=r
    data.bevel_resolution=3 if curve else 1
    spl=data.splines.new('BEZIER' if curve else 'POLY')
    pts=spl.bezier_points if curve else spl.points
    pts.add(len(points)-1)
    for p,k in zip(pts,points):
        if curve:
            p.co=k
            p.handle_left_type=p.handle_right_type='AUTO'
        else: p.co=(*k,1)
    return obj(n,data,(0,0,0),c)
fontdir=Path('/System/Library/Fonts/Supplemental')
def font(s):
    return bpy.data.fonts.load(str(fontdir/s)) if (fontdir/s).is_file() else bpy.data.fonts[0]
sans=font('Arial Bold.ttf')
mono=font('Courier New Bold.ttf')
def txt(x,y,z,s,size,c=white,rot=0,f=sans,back=False,align='CENTER'):
    data=bpy.data.curves.new('Silk','FONT')
    data.font=f
    data.align_x=align
    data.align_y='CENTER'
    data.body=str(s)
    data.size=size*1.35
    data.resolution_u=4
    o=obj(str(s),data,(x,y,z),c)
    o.rotation_euler=(math.pi if back else 0,0,math.radians(rot))
    return o

def usb(x,y,z,sign=1):
    box(x,y,z+1.62,8.65,7.1,3.24,silver,.58,'USB-C')
    box(x,y+sign*3.49,z+1.62,7.8,.29,2.45,black,.14)
    box(x,y+sign*3.65,z+1.62,6.3,.1,.55,dark)
    for dx in (-2,2): box(x+dx,y-.9*sign,z+3.244,1.4,.5,.012,carbon)
def smd(x,y,z,k=1,cap=False):
    box(x,y,z+.31,2.1*k,.96,.62,silver,.08)
    box(x,y,z+.33,1.28*k,1,.69,mat('b8a17c') if cap else black,.08)
def ic(x,y,z,w,h,pins):
    box(x,y,z+.53,w,h,1.06,carbon,.14)
    disk(x-w*.32,y+h*.29,z+1.065,.23,.02,dark)
    for d in (-1,1):
        for i in range(pins): box(x+d*(w/2+.35),y+((i+.5)/pins-.5)*h,z+.22,1.2,h/pins*.53,.4,silver,.06)

group('Table')
ground=mat('bcd3d8',.75)
box(0,0,-3,900,900,6,ground)
for i in range(-25,26):
    for a in [True,False]:
        box(0 if a else 10*i,10*i if a else 0,.005,540 if a else .095,.095 if a else 540,.01,mat('aac3c9'))

# 2.54 mm pitch, ten holes and two empty pitches over the centre channel.
bx=57
p=2.54
def py(r): return 25.4-(r-1)*p
def rail_y(i): return 22.86-((i-1)//5+(i-1))*p
def hole(tag):
    s,k=tag[0],int(tag[1:])
    if s in '+-': return (bx+(21.5 if s=='+' else 24.04),rail_y(k))
    return (bx+(-1 if s=='L' else 1)*5.5*p,py(k))
def sockets(centers):
    # One bevel mesh and dark contact layer per strip.
    vs,fs,inside,fi=[],[],[],[]
    for x,y in centers:
        base=len(vs)
        for r,z in [(1,10.025),(.51,10.18)]:
            vs.extend((x+r*i,y+r*j,z) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1)))
        fs.extend((base+i,base+(i+1)%4,base+4+(i+1)%4,base+4+i) for i in range(4))
        b=len(inside)
        inside.extend((x+.54*i,y+.54*j,10.04) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1)))
        fi.append((b,b+1,b+2,b+3))
    obj('Moulded sockets',mesh(vs,fs),(0,0,0),mat('d9dad8'))
    obj('Recesses',mesh(inside,fi),(0,0,0),mat('444750'))
bread=group('Breadboard')
box(bx+27.5,-41,1.05,118,184,2.1,black,1)
for dx in (-7,27.5,62):
    disk(bx+dx,40,2.2,5.7,.2,dark)
    disk(bx+dx,40,2.31,4.57,.1,mat('111318'))
    disk(bx+dx,40,2.4,3.85,.1,ground)
for shift in (0,55):
    origin=bx+shift
    cy=py(32)
    box(origin,cy,5,36,164,6,ceramic,.55)
    holes=[]
    for sign in [-1,1]:
        box(origin+sign*10.15,cy,8.8,15.65,164,2.4,ivory,.4)
        box(origin+sign*22.75,cy,6,9,164,8,ivory,.44)
        for i in range(5):
            x=origin+sign*(1.5+i)*p
            holes.extend((x,py(r)) for r in range(1,64))
            txt(x,py(1)+1.98,10.06,('edcba' if sign==-1 else 'fghij')[i],1.18,dark)
        for r in [1]+list(range(5,64,5)):
            txt(origin+sign*16.45,py(r),10.03,r,1.05,dark)
        for delta,col,label in ((-1.27,red,'+'),(1.27,sky,'-')):
            x=origin+sign*22.77+delta
            holes.extend((x,rail_y(i)) for i in range(1,51))
            box(x+delta*1.28,cy,10.016,.42,155,.027,col)
            txt(x,26.4,10.04,label,2.5,col)
    sockets(holes)

kit=group('ESP32-S3', (bx,0,0))
for col,side in [(-1,'L'),(1,'R')]:
    for i,pin in enumerate(D['sides'][side],1):
        y=py(i)
        x=col*4.5*p
        box(x,y,11.34,2.45,2.49,2.68,black,.13)
        box(x,y,9.52,.62,.62,10.2,gold,.06)
        disk(x,y,14.12,.89,.15,gold)
        disk(x,y,14.26,.6,.22,silver)
        txt(x-col*1.53,y,14.075,pin,1.05 if len(pin)<3 else .8)
box(0,2.05,13.35,25.4,62.74,1.4,black,.25,'DevKitC')
for sign in (-1,1):
    x=sign*6
    usb(x,30.55,14)
    txt(x,26,14.08,'USB' if sign<0 else 'UART',1.34)
    box(x,20.5,14.9,4.4,3.8,1.7,silver,.23)
    disk(x,20.5,16.13,1.24,.85,carbon)
    txt(x,17.55,14.08,'RST' if sign<0 else 'BOOT',1.04)
ic(-1,13.6,14.08,4.8,4.7,7)
ic(-1.4,2.5,14.08,6.8,4.65,3)
for y in (7.3,20,23):
    for x in (-2,2): smd(x,y,14.08,1.1,y==23)
for i in range(5):
    smd(-7.55,6.95-i*1.64,14.08,1.12,i%2)
    smd(6.1,14.95-i*1.64,14.08,.92,i%2)
box(5.9,4.7,14.88,3.35,3.35,1.6,white,.18)
disk(5.9,4.7,15.7,1.14,.05,mat('e0daad'))
txt(5.9,1.75,14.08,'RGB',1)
box(0,-18.65,14.65,18,25.7,1.1,green,.2)
for x in (-8.85,8.85):
    for i in range(14): box(x,-6.9-i*1.38,14.85,.54,.74,1.5,gold,.07)
box(0,-15.94,16.14,16.62,19.4,2.1,silver,.35,'RF shield')
txt(0,-13.45,17.22,'ESP32-S3',2.02,dark)
txt(0,-16.28,17.22,'WROOM-1',1.36,dark)
txt(0,-19.56,17.22,'N16R8',1.08,dark)
line([(-7,-30,15.28),(-7,-27,15.28),(-4,-27,15.28),(-4,-30,15.28),(0,-30,15.28),(0,-27,15.28),(3,-27,15.28),(3,-30,15.28),(7,-30,15.28),(7,-26,15.28)],gold,.27,False)
# Component face rotated 180 degrees relative to Good Display figure 1.
# Local X runs from the ribbon connectors to the Pi socket.
ax=-18.7
az=43
bod=group('FTS02',(ax,0,az))
box(0,0,-.75,58.6,54.7,1.5,blue,.65,'ESP32-FTS02')
for y in (-24.7,24.7):
    for i in range(18):
        x=-24+i*p
        if (y>0 and (i<2 or i>14)) or (y<0 and i>9):
            disk(x,y,.015,.82,.07,nickel)
            box(x,y,-2.75,2.48,2.48,2.5,black,.1)
            box(x,y,-6.6,.7,.7,6,gold,.04)
for y in (-20,20):
    disk(25.4,y,.01,1.1,.07,navy)
    disk(25.4,y,.08,.84,.04,black)
for i in range(5):
    y=-14+.64*i
    line([(-16,y,.04),(13,y,.04),(17,y+4,.04),(26,y+4,.04)],navy,.14,False)
    line([(-16,8+.51*i,.04),(-4,8+.51*i,.04),(1,3+.51*i,.04),(8,3+.51*i,.04)],navy,.11,False)
for y,tag,flag in [(10.55,'E-Paper','P5'),(-6.3,'TP-FPC1','P6'),(-18.0,'TP-FPC2','P7')]:
    wide=y>0
    w=16 if wide else 7.15
    x=-26.5 if y>-17 else -24.4
    box(x,y,.89,5.35,w,1.78,ivory,.25,tag)
    box(x+1.53,y,1.73,2.35,w-1.36,.62,black,.1,'Latch')
    box(x-2.65,y,1,.12,w-1.55,.59,dark)
    for d in (-1,1):
        box(x+.1,y+d*(w/2+.3),.1,3.4,1.4,.2,silver)
    n=24 if wide else 6
    for i in range(n):
        box(x+3,y+.5*(i-(n-1)/2),.24,1,.25,.48,silver,.03)
    txt(x+5.45,y,.09,tag,1.47 if wide else 1.12,white,90)
    txt(x-.25,y-w/2-1.58,.09,flag,1.22)
txt(-16.9,-18,.09,'3.7',1.21,white,90)
txt(21.7,0,.09,'Raspberry Pi',1.5,white,90)
txt(8.3,-22.1,.09,'ESP32-FTS02',2.15)
txt(7.6,-18.9,.09,'v3.0-20250819',1.05)
for x in (-8,-4,0):
    disk(x,-8.4,.09,1.3,.11,white)
    disk(x,-8.4,.16,1.1,.07,navy)
    disk(x,-8.4,.24,.54,.11,gold)
for i in range(4):
    smd(-15,-3.4+i*1.7,.05,1.3,i%2)
    smd(-9.6,-3.4+i*1.7,.05,1.2,i%3)
    smd(-17.8,15.3+i*1.7,.05,1.2,True)
    smd(-2.1,13.5+i*1.74,.05,1.1,i%2)
    for x in (4.7,8.3,17.2):
        smd(x,10.18+i*1.76,.05,1,i==0)
ic(13,13.1,.09,3.22,3.4,3)
ic(-2.8,2,.09,4.4,3.37,2)
box(21,13.48,1.67,4.8,4.75,3.3,dark,.28)
txt(21,13.48,3.34,'100',1.07,ceramic)
# P3. The 0.47 mark is on the right in this view.
box(-9.6,-24.92,1.12,7.34,3.54,2.24,nickel,.25)
box(-9.6,-26,2.25,5.7,1.38,.18,black,.04)
box(-7.93,-26.55,2.69,1.43,2.94,1.4,white,.12)
txt(-9.6,-20.24,.1,'P3',1.56)
txt(-4.26,-24.5,.1,'0.47',1.29)
txt(-15.25,-24.5,.1,'2.2',1.26)
usb(17.7,24.5,0)
box(8,24,1.32,5.7,2.4,2.7,ivory,.16)
box(-1,24,1.7,5.2,6,3.4,black,.16)
for i in range(4): box(-1.5,22.12+i*1.25,3.46,1.45,.63,.35,white)
box(-14,24.58,1.1,7.3,4.56,2.2,ivory,.1)
box(-14,23,2.2,5.2,1.72,.86,black)
txt(-12,19.9,.1,'FL-FPC',1.16)
txt(12,7.23,.1,'Front Light',1.52)
line([(-5.5,26,.08),(-5.5,9.7,.08),(-2,6.1,.08),(24,6.1,.08),(24,26,.08)],white,.1,False)
# Rear edge connector. Rotating to the bench view puts pin 1 at negative Y.
box(26.15,0,-5.38,5.2,50.8,7.75,black,.12,'P1')
def socket(n): return (26.15+(1.27 if n%2 else -1.27),-24.13+((n-1)//2)*p)
for n in range(1,41):
    x,y=socket(n)
    disk(x,y,.09,.87,.09,silver)
    disk(x,y,.18,.46,.17,gold)
    box(x,y,-9.33,1.71,1.71,.18,dark)
    box(x,y,-9.44,1.04,1.04,.09,mat('0d0e11'))
for x,y,t in [(27,-26.28,'P1'),(24.3,-26.27,'2'),(24,26.38,'40'),(27,26.38,'39'),(21.8,-19.05,'GND'),(16,0,'Raspberry Pi')]:
    txt(x,y,-1.58,t,1.26 if x>20 else 1.93,white,-90,back=True)
box(-21.4,13.63,-2.39,15,14.55,1.84,silver,.38,'Empty microSD')
box(-29.06,13.63,-2.41,.33,12.86,1.37,black)
txt(-11.62,13,-1.58,'Micro SD',1.48,white,-90,back=True)
for i in range(6):
    x=-11+i*2
    line([(x,-22,-1.52),(x,-6,-1.52),(x+7,1,-1.52),(x+7,21,-1.52)],navy,.19,False)
    for y in (-24.7,24.7): disk(x,y,-1.6,.86,.16,nickel)
# Plinth, paper shims, and e-paper glass.
group('Stand')
box(-82.2,6.3,16.95,155,78,33.9,mat('b8804c'),.97,'Cardboard box')
box(-82.2,6.3,31.22,156,79,4.56,mat('c79561'),.62)
for i in range(10):
    box(-104.4,11,34.37+i*.88,96.5,57.8,.86,ceramic if i%3 else ivory,.14,'Paper')
px=-103
disp=group('Panel',(px,10.95,43))
box(0,0,.76,92.99,53,1.48,black,.47,'GDEY037T03-T02')
box(-1.95,0,1.514,88.3,51,.09,mat('a8ad9e'),.04)
box(-2.64,0,1.584,81.54,47.04,.14,mat('e1e2d9'),.055,'416 x 240')
show=group('Ink',(px-2.64,10.95,44.67))
txt(-37.5,17.2,.03,'Hello, E-ink DAP',3.4,black,f=mono,align='LEFT')
txt(-37.5,8.8,.03,'416 x 240, UC8253, partial update test below',1.97,black,align='LEFT')
line([(-37.63,0,.03),(1.55,0,.03),(1.55,-11.76,.03),(-37.63,-11.76,.03),(-37.63,0,.03)],black,.13,False)
txt(-34.5,-6.58,.03,'partial 5',3.39,black,f=mono,align='LEFT')
group('Cables')
box(-51.69,10.55,43.96,10.38,12.55,.19,orange,.04,'Display FPC')
for i in range(24):
    box(-51.65,10.55+(i-11.5)*.5,44.06,9.6,.18,.025,gold)
# Relaxed 6-way flex with a rise above the paper. Approximate bends only.
group('Touch ribbon')
vs=[]; fs=[]
for i in range(81):
    t=i/80
    x=-56.76+12.05*t
    y=-6.05-11.95*(3*t*t-2*t*t*t)
    z=44+6.67*math.sin(t*math.pi)**2
    for off in (-1.8,1.8): vs.append((x,y+off,z))
    if i: fs.append((2*i-2,2*i-1,2*i+1,2*i))
flex=obj('Touch FPC',mesh(vs,fs),(0,0,0),orange)
flex.modifiers.new('Flex','SOLIDIFY').thickness=.14
for i in range(6):
    line([(x,y+.53+i*.51,z+.11) for x,y,z in vs[::2]],gold,.075,False)
# Two 10 cm feeds, followed by thirteen jumpers, rising out of the breadboard.
def plug(x,y,z):
    box(x,y,z,2.39,2.39,11.9,black,.17,'DuPont')
    box(x,y,z+4.5,2.45,2.45,.7,carbon,.07)
group('Power')
for a,b,c in [('R22','+5',red),('L1','-5',black)]:
    x,y=hole(a)
    X,Y=hole(b)
    plug(x,y,16)
    plug(X,Y,16)
    mid=[(x+10,y-3,31),(X+6,Y-10,34)] if c==red else [(x+5,y-7,32),(X-11,y-9,34)]
    line([(x,y,22),(x,y,25),*mid,(X,Y,25),(X,Y,22)],c,.79)
group('Jumpers')
for i,w in enumerate(D['wires']):
    sx,sy=socket(w['n'])
    sx+=ax
    x,y=hole(w['end'])
    plug(x,y,16)
    plug(sx,sy,az-15.3)
    c=mat(w['color'][1:],.37)
    top=38+((i*5)%7)*2.58
    way=[(sx,sy,az-21),(sx,sy,16),(sx+5,sy,11+.54*i),
         (22+i*.73,sy*.74+y*.24,25+i*.98),(x-10,y+2*math.sin(i),top),
         (x,y,29),(x,y,21.5)]
    line(way,c,.71,n=w['id']+' '+w['label'])

def area(x,y,z,size,power):
    d=bpy.data.lights.new('Softbox','AREA')
    d.energy=power
    d.shape='DISK'
    d.size=size
    o=bpy.data.objects.new('Studio',d)
    sc.collection.objects.link(o)
    o.location=(x,y,z)
    o.rotation_euler=Vector((-x,-y,-z)).to_track_quat('-Z','Y').to_euler()
area(-130,-110,235,155,910000)
area(90,150,180,150,505000)
area(195,-100,90,120,145000)

def view(name,center,direction,width,visible=None,quality=14):
    args=sys.argv[sys.argv.index('--')+2:]
    if args and name not in args: return
    for k,g in groups.items():
        for o in g.children:
            o.hide_render=bool(visible is not None and k!='Table' and k not in visible)
    camera.location=Vector(center)+Vector(direction).normalized()*470
    camera.rotation_euler=(Vector(center)-camera.location).to_track_quat('-Z','Y').to_euler()
    cam.ortho_scale=width
    sc.render.resolution_x=1920 if name=='bench' else 1440
    sc.render.resolution_y=int(sc.render.resolution_x*2/3)
    sc.cycles.samples=quality
    sc.render.filepath=str(out/(name+'.jpg'))
    bpy.ops.render.render(write_still=True)

if __name__ == '__main__':
    view('bench',(-32,1,24),(42,-168,320),289,quality=20)
    view('wide',(-53,-3,42),(26,-87,330),90,['Panel','Stand','Cables','FTS02','Jumpers'])
    view('ribbons',(-53,-3,42),(26,-87,330),90,['Panel','Stand','Cables','Touch ribbon','FTS02','Jumpers'])
    view('stand',(-20,0,26),(150,-310,106),112,['Stand','FTS02','Jumpers','Breadboard','ESP32-S3','Power'])
    kit.location.z=18
    view('place',(64,0,20),(145,-176,259),114,['Breadboard','ESP32-S3'])
    kit.location.z=0
    bod.location.z=11.1
    view('selector',(ax,0,10),(0,-38,340),94,['FTS02'])
    bod.rotation_euler=Euler((math.pi,0,-math.pi/2),'XYZ')
    bod.location.z=3.86
    view('rear',(ax,-3,6),(0,-35,360),94,['FTS02'])
