"""Python scene graph and a Metal rasterizer for the breadboard animation."""
import ctypes as ct
import math
import os
import struct
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
WIDTH, HEIGHT = 1920, 1080
FPS = 24
X=np.array([1.,0.,0.])
Y=np.array([0.,1.,0.])
Z=np.array([0.,0.,1.])
ORIGIN=np.zeros(3)

def unit(x):
    return x/np.linalg.norm(x, axis=-1,keepdims=True)

def smooth(t,a=0,b=1):
    k=min(max((t-a)/(b-a),0),1)
    return k*k*(3-2*k)

def move(x,y=0,z=0):
    m=np.eye(4)
    m[:3,3]=x if np.ndim(x) else (x,y,z)
    return m

def rot(angle,axis=1):
    m=np.eye(4)
    i=(axis+1)%3
    j=(axis+2)%3
    m[i,i]=m[j,j]=math.cos(angle)
    m[j,i]=math.sin(angle)
    m[i,j]=-m[j,i]
    return m

def point(m,p):
    return m[:3,:3]@p+m[:3,3]

def camera(center,eye,span,viewport=(0,140,1920,800),up=Z,focus=ORIGIN,
           glow=0.,normal=Z,radius=1.06):
    def matrix(direction,up,width,height):
        right=unit(np.cross(up,direction))
        basis=np.array([right*2/width,np.cross(direction,right)*2/height,-direction/800])
        m=np.eye(4)
        m[:3,:3]=basis
        m[:3,3]=[0,0,.5]-basis@center
        return m.T.ravel()
    eye=unit(np.array(eye))
    lamp=unit(np.array([-.46,-.49,1.]))
    h=span*viewport[3]/viewport[2]
    size=max(span,h)*1.7
    return np.concatenate((matrix(eye,up,span,h),matrix(lamp,Z,size,size),
                           eye,[0],lamp,[size*.00032],focus,[glow],normal,[radius],viewport))

def color(h):
    return int(h.lstrip('#'),16)

def rgb(h):
    return [(h>>k&255)/255 for k in (16,8,0)]

def mix(a,b,t):
    return a+(b-a)*t

def bez(points,count):
    a,b,c,d=points
    t=np.linspace(0,1,count)[:,None]
    return (1-t)**3*a+3*t*(1-t)**2*b+3*t*t*(1-t)*c+t**3*d

def lead_curve(a,b,normal,index,extra):
    """Stiff crimp exits and flexible insulation. Vary the arch height
    to conserve the nominal free cable length while either end moves."""
    # a, b at backs of the two crimp housings
    if index==0:
        side1,side2=np.array([6,-6,0]),np.array([8,-3,0])
        target=78
    elif index==1:
        side1,side2=np.array([-5,8,0]),np.array([9,12,0])
        target=78
    else:
        side1=np.array([0,(index%3-1)*1.5,0])
        side2=np.array([0,(index%4-2)*1.3,0])
        target=176
    # At the underside the first tangent points down. Round the free
    # end beneath the board before the cable starts to rise.
    dip=smooth(-normal[2],-.35,.84)
    d=normal*7.5
    k=a+d
    h=k+mix(normal*3,13*X-2*Z,dip)
    head=bez((a,k,k+dip*(5*X-4*Z),h),10)
    pivot=(a+b)/2+side1*.35+side2*.35
    if index==1:
        pivot+=Y*7
    if index>=2:
        pivot+=Y*((index-8)*1.62+extra)
    pivot[2]=max(h[2],b[2])+5
    e=unit(b[:2]-a[:2]+[.0001,0])
    tangent=np.r_[e,0]*max(6,np.linalg.norm(b[:2]-a[:2])*.187)
    def path(lift,n):
        mid=pivot+Z*lift
        q=h+mix(normal,X,dip)*max(6,lift*.68)+side1
        r=b+Z*max(7,(mid[2]-b[2])*.7)+side2
        return np.vstack([head[:-1],bez((h,q,mid-tangent,mid),n)[:-1],
                          bez((mid,mid+tangent,r,b),n)])
    # Secant iteration keeps the curve continuous during placement.
    lift=max(6,(target-np.linalg.norm(b-h))*.56+8)
    for _ in range(4):
        coord=path(lift,10)
        length=np.linalg.norm(np.diff(coord,axis=0),axis=1).sum()
        lift=max(3,lift+(target-length)*.64)
    return path(lift,29)

def tube(path,r,c,metal=0.,sides=12):
    d=unit(np.gradient(path,axis=0))
    axis=Y if abs(d[:,1]).max()<.97 else X
    a=unit(np.cross(d,axis))
    b=np.cross(d,a)
    angles=np.arange(sides+1)*math.tau/sides
    normals=(a[:,None,:]*np.cos(angles)[None,:,None]
             + b[:,None,:]*np.sin(angles)[None,:,None])
    q=np.empty((len(path),sides+1,8),np.float32)
    q[:,:,:3]=path[:,None,:]+r*normals
    q[:,:,3:6]=normals
    q.view(np.uint32)[:,:,6]=c
    q[:,:,7]=metal
    return np.stack((q[:-1,:-1],q[1:,:-1],q[1:,1:],q[:-1,:-1],q[1:,1:],q[:-1,1:]),2).reshape(-1,8)

class Metal:
    def __init__(self,work,ss=2):
        self.lib=ct.CDLL(str(work/'studio.dylib'))
        self.mesh={}
        with (work/'bench.mesh').open('rb') as f:
            while h:=f.read(36):
                name,n=struct.unpack('<32sI',h)
                self.mesh[name.rstrip(b'\x00').decode()]=len(self.mesh)
                f.seek(n*32,1)
        rc=self.lib.initialize(os.fsencode(HERE/'studio.metal'),os.fsencode(work/'bench.mesh'),
                               WIDTH,HEIGHT,ss)
        if rc:
            raise RuntimeError(f'Metal initialization failed ({rc})')
        self.lib.renderFrame.restype=ct.c_void_p
        self.lib.renderFrame.argtypes=[ct.c_void_p,ct.c_int,ct.c_void_p,ct.c_int,ct.c_void_p,ct.c_int,ct.c_int,ct.c_void_p]
    def draw(self,scene,ui):
        cameras=np.array(scene.views,dtype='f')
        instances=np.array([[*mat.T.ravel(),*tint,self.mesh[name],mask]
                            for name,mat,tint,mask in scene.objs],dtype='f')
        all_flex=scene.flex+scene.previous
        tubes=np.vstack(all_flex).astype('f',copy=False) if all_flex else np.empty((0,8),'f')
        pixels=self.lib.renderFrame(cameras.ctypes.data,len(cameras),instances.ctypes.data,len(instances),
                                    tubes.ctypes.data,len(tubes),sum(map(len,scene.flex)),ui)
        if not pixels: raise RuntimeError('render failed')
        return (ct.c_ubyte*(WIDTH*HEIGHT*4)).from_address(pixels)

class Scene:
    def __init__(self):
        self.objs=[]
        self.flex=[]
        self.previous=[]
        self.views=[]
    def add(self,name,mat=np.eye(4),tint=(0,0,0,0),mask=7):
        self.objs.append((name,mat,tint,mask))
    def view(self,*args,**kwargs):
        self.views.append(camera(*args,**kwargs))
