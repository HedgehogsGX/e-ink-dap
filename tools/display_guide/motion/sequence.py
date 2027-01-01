"""Shots and the assembly's rig. Scene units are millimetres and seconds."""
from dataclasses import dataclass
from functools import lru_cache
from math import pi, sin
from pathlib import Path
import json

import numpy as np
from render import (FPS, Scene, Z, Y, X, ORIGIN, color, rgb, move, rot, point, mix,
                    tube, lead_curve, smooth)

AF = -76.0                 # adapter centre on the cardboard support
SHIFT = AF + 18.7
AXIS = AF + 26.15          # turn around the long axis of the socket
BACK = move(AXIS,0,4.35) @ rot(-pi) @ move(-26.15)
FRONT = move(AF,0,43.5)
WIDE = (0,100,1920,834)
LEFT, RIGHT = (0,187,960,635), (960,187,960,635)
INSET = (719,659,482,269)
FULL = (0,0,1920,1080)
BEAT = 4.0

@dataclass
class Shot:
    key: str
    name: str
    captions: tuple
    n: int
    wire: int = -1
    chapter: str = ''

    def cue(self,t):
        return max(i for i,(sec,_) in enumerate(self.captions) if t>=sec)

def sequence(wires):
    shots=[]
    def add(key,name,secs,*cues,wire=-1,chapter=''):
        shots.append(Shot(key,name,cues,round(secs*FPS),wire,chapter))

    def wire(i):
        w=wires[i]
        tag=w['end']
        if i<2:
            title=['Red jumper   /   3.3 V','Black jumper   /   Ground'][i]
            start=['Insert one end beside 3V3 in the last row on the right.',
                   'Plug one end beside G in the first row on the left.'][i]
            end=['Plug the other end into hole 5 of the red + rail.',
                 'Run the wire across the USB end to hole 5 of the blue − rail.'][i]
            chapter=['Red jumper · R22 (3V3) to red rail hole 5',
                     'Black jumper · L1 (G) to blue rail hole 5'][i]
        else:
            title=w['id']+'   /   '+w['label']
            k=w['n']
            row='edge' if k%2 else 'inner'
            start=f'Insert the first end in pin {k}, {row} row, column {(k+1)//2} from the right.'
            if k==1: start='Start at pin 1, the corner hole beside P1. Leave 2 and 4 empty.'
            if k==6: start='Insert the first end in pin 6, directly below the GND marking.'
            if k==24: start='Insert the first end in pin 24, directly behind pin 23.'
            if tag[0] in '+-':
                rail='red +' if tag[0]=='+' else 'blue −'
                end=f'Plug the other end into hole {tag[1:]} of the {rail} rail.'
            else:
                side='right' if tag[0]=='R' else 'left'
                end=f'Plug the other end beside {w["pin"]}, row {tag[1:]} on the {side}.'
            dest=f'{rail} rail hole {tag[1:]}' if tag[0] in '+-' else f'{tag} (GPIO {w["pin"]})'
            chapter=f'{w["id"]} {w["label"]} · pin {k} to {dest}'
        add('wire'+str(i),title,2*BEAT,(0,start),(BEAT,end),wire=i,chapter=chapter)

    add('open','ESP32-S3   /   3.7-inch e-paper + touch',4,
        (0,'Start with USB unplugged. Leave the battery and microSD card out.'),
        chapter='Breadboard and ESP32-S3')
    add('align','Line up both headers',5,
        (0,'Use the left strip. Point both USB ports toward the three round holes.'))
    add('hover','Find the first row',4,
        (0,'From the USB end, line up the first pins with b and i in row 1.'))
    add('seat','Seat the ESP32-S3',6,
        (0,'Press evenly along both long edges. Keep off the shield and buttons.'),
        (3.5,'Stop when both black header strips sit flush.'))
    add('check','Check the two outside columns',4,
        (0,'Leave one free hole beside every pin. Count rows from the USB end.'))
    wire(0)
    wire(1)
    add('rails','Check the power rails',5,
        (0,'Use 3V3 only. Check both rails and leave the 5V pin at R2 empty.'),
        chapter='Power check and selftest')
    add('usb','Test the DevKitC alone',11,
        (0,'Connect a USB data cable to the left port marked USB. Leave UART empty.'),
        (4,'Run  pio run -e selftest -t upload  and look for 0 faults in the monitor.'),
        (8,'Unplug USB before connecting the display adapter.'))
    add('select','Set the FTS02 resistor switch',6,
        (0,'Slide P3 toward 0.47 for the UC8253 display.'),
        (3,'Leave the front light controls and the adapter’s USB-C port alone.'),
        chapter='FTS02 switch and rear socket')
    add('flip','Find the rear socket',5,
        (0,'Turn the adapter face down. Keep the microSD slot empty.'))
    add('edge','Read the socket from the P1 end',6,
        (0,'Face the socket edge toward you. Pin 1 is at the right.'),
        (3,'Odd pins run along the edge. The inner row starts at pin 2.'))
    add('orient','Follow one jumper at a time',5,
        (0,'Use 20 cm male-to-male leads. Leave slack so the adapter can turn over.'))
    for i in range(2,len(wires)):
        wire(i)
    add('audit','Count the connections',5,
        (0,'Check all 13 adapter leads. Pins 2 and 4 must stay empty.'),
        chapter='Turn and support the adapter')
    add('turn','Turn the adapter face up',9,
        (0,'Hold the leads together at the socket. Lift the adapter without pulling.'),
        (4.5,'Turn it gently. Rest it on cardboard with the socket over the edge.'))
    add('clear','Check the overhang',4,
        (0,'Keep about 15 mm over the edge so the plugs hang freely.'))
    add('place','Support the glass',6,
        (0,'Keep USB unplugged. Hold the glass by its edges, display side up.'),
        (3,'Shim the panel with paper to line up the wide ribbon with P5.'),
        chapter='Display ribbon · P5')
    add('p5','P5   /   E-Paper   ·   24 pins',11,
        (0,'Lift the dark latch gently. Stop if it resists.'),
        (3,'Match gold pads to the slot contacts. Never twist the ribbon.'),
        (6,'Slide the wide ribbon straight into P5. Close the latch flat.'))
    add('p7','P7   /   TP-FPC2   ·   6 pins',10,
        (0,'Open TP-FPC2 marked 3.7. Leave TP-FPC1 empty.'),
        (3,'Face the gold pads toward the contacts. Keep a gentle curve.'),
        (6,'Slide the narrow ribbon into P7 and press the latch flat.'),
        chapter='Touch ribbon · P7')
    add('finalusb','Power the assembled prototype',6,
        (0,'Check 3V3 and ground again. Only the ESP32’s USB port gets power.'),
        (3,'Plug the USB data cable into the port marked USB.'),
        chapter='Display and touch tests')
    add('test','Display test   /   Expected result',9,
        (0,'Run  pio run -e bringup_epd -t upload  for the screen test.'),
        (4,'Look for “Hello, E-ink DAP” and five updates inside the box.'))
    add('finish','Touch test   /   Expected result',8,
        (0,'Next run  pio run -e bringup_touch -t upload  and open the serial monitor.'),
        (4,'Look for address 0x38, then tap the screen and check for DOWN and UP.'))
    return shots

def insertion(t):
    # Free end out of the close-up, held above its exact hole, then seated.
    return 9.55*(1-smooth(t,1.65,3.36)) + 31*(1-smooth(t,-.16,1.18))

def cable_mesh(a,b,normal,i,shade,sway):
    path=lead_curve(a,b,normal,i,sway)
    return tube(path,.68,shade)

def touch(scene,offset,high,free):
    """Six traces follow a moving flex. Both ends stay tangent to their sockets."""
    u=np.linspace(0,1,57)
    p0=SHIFT-56.76+offset
    p1=SHIFT-44.75-3.7*free+offset
    path=np.column_stack((mix(p0,p1,u),-6.05-11.95*u*u*(3-2*u),
            44.0+high+(.5+free*1.4)*u*u*(3-2*u)+(6.67+.74*free)*np.sin(pi*u)**2))
    normal=np.cross(np.gradient(path,axis=0),Y)
    normal/=np.linalg.norm(normal,axis=1)[:,None]
    edge=np.zeros((len(u),2,8),dtype='f')
    edge[:,:,:3]=path[:,None,:]+np.array([[-1.8],[1.8]])*Y
    edge[:,:,3:6]=normal[:,None,:]
    edge.view('uint32')[:,:,6]=0xe98c20
    scene.flex.append(np.stack((edge[:-1,0],edge[1:,0],edge[1:,1],edge[:-1,0],
                                edge[1:,1],edge[:-1,1]),1).reshape(-1,8))
    for d in (-1.8,1.8):
        scene.flex.append(tube(path+Y*d,.09,0xd46a12,sides=6))
    for j in range(6):
        scene.flex.append(tube(path+Y*((j-2.5)*.51)+.075*normal,.067,0xf9bd45,.47,6))

def guides(scene,holes,gap):
    if gap<.18: return
    for hole in holes:
        for z in np.arange(.09,min(gap,9),.94):
            q=hole+Z*z
            scene.flex.append(tube(np.array([q,q+Z*min(.51,gap-z)]),.072,0xf7a70a,sides=6))

class Animation:
    def __init__(self,work):
        self.layout=json.loads((work/'layout.json').read_text())
        self.wires=self.layout['wires']
        self.shots=sequence(self.wires)
        self.solved={}

    def rig_wire(self,s,i,board,angle,now,local,cache):
        active=i==now
        previous=0<=i<now
        w=self.wires[i]
        a,b=np.array(w['a']),np.array(w['b'])
        theta=0. if i<2 else angle+pi
        if i>=2: a=point(board,a)
        normal=rot(theta)[:3,2]
        j,k=(insertion(local),insertion(local-BEAT)) if active else (0.,0.)
        m=move(a+j*normal)@rot(theta)
        n=move(b+k*Z)
        shade=color(w['color'])
        tint=(*rgb(shade),-2. if previous else 1.)
        for tr in (m,n):
            s.add('Plug',tr,(0,0,0,-1 if previous else 0))
            s.add('Collar',tr,tint)
        key=(i,cache)
        if active or not cache or key not in self.solved:
            sway=(1.75*sin(local*2.3)*smooth(j+k,0,8)) if active else 0
            mesh=cable_mesh(point(m,11.75*Z),point(n,11.75*Z),normal,i,shade,sway)
            if cache and not active: self.solved[key]=mesh
        else:
            mesh=self.solved[key]
        (s.previous if previous else s.flex).append(mesh)
        if active:
            guides(s,[a],j-5.77)
            guides(s,[b],k-5.77)
        return a,b,j,k

    def assembly(self,shot,t):
        s=Scene()
        k=shot.key
        idx=shot.wire
        wire=idx>=0
        pre=k in ('align','hover','seat','check','rails','usb') or (wire and idx<2)
        front=k in ('open','clear','place','p5','p7','finalusb','test','finish')
        angle=-pi
        board=BACK
        support=0 if front else None
        s.add('Table')
        s.add('Breadboard')
        dz=0
        if k=='align': dz=mix(26,13,smooth(t,.8,5.))
        if k=='hover': dz=mix(13,7.65,smooth(t,0,3.4))
        if k=='seat': dz=7.65*(1-smooth(t,.5,3.85))
        s.add('ESP32-S3',move(57,0,dz))
        if dz>5.82:
            guides(s,[np.array([57+sign*11.43,25.4-2.54*j,10.2])
                      for j in (0,21) for sign in (-1,1)],dz-5.78)
        if k=='hover':
            u=np.linspace(0,2*pi,36)[:,None]
            for side in (-1,1):
                ring=[57+side*11.43,25.4,10.24]+1.03*(X*np.cos(u)+Y*np.sin(u))
                s.flex.append(tube(ring,.147,0xffb411,sides=8))
        if k in ('usb','finalusb','test','finish'):
            # The cable approaches the native USB connector from the far end.
            slide=0
            if k=='usb': slide=1-smooth(t,.32,3.5)+smooth(t,8.35,10.4)
            if k=='finalusb': slide=1-smooth(t,2.65,5.7)
            s.add('USB cable',move(51,27.2+33*slide,15.64))

        if front:
            board,angle=FRONT,0
        elif k in ('select','flip'):
            f=smooth(t,.15,4.65) if k=='flip' else 0
            angle=-pi*f
            board=move(AXIS+26.15,0,mix(9.62,4.35,f)+32*sin(pi*f))@rot(angle)
        elif k=='turn':
            lift=smooth(t,.28,2.84)
            f=smooth(t,2.6,6.25)
            drop=smooth(t,6.54,8.8)
            height=mix(4.35,78,lift)-34.5*drop
            angle=-pi*(1-f)
            board=move(AXIS+17*(lift-drop),0,height)@rot(angle)@move(-26.15)
            support=-183*(1-smooth(t,5.55,7.26))
        if support is not None:
            s.add('Stand',move(SHIFT+support))
        if not pre:
            s.add('FTS02',board)
            slider=-3.32*(1-smooth(t,.7,2.59)) if k=='select' else 0.
            s.add('P3 slider',board@move(slider))
            for name,px,py in (('P5',-23.8,10.55),('P7',-21.7,-18.0)):
                aperture=smooth(t,.66,2.36)-smooth(t,7.55,9.1) if k==name.lower() else 0.
                pivot=np.array([px,py,1.42])
                s.add(name+' latch',board@move(pivot)@rot(aperture*pi/2)@move(-pivot))
        count=idx+1 if wire else (0 if k in ('align','hover','seat','check') else
                                  2 if k in ('rails','usb','select','flip','edge','orient') else 15)
        for i in range(count):
            cache='front' if front or i<2 else (None if k=='turn' else 'back')
            ends=self.rig_wire(s,i,board,angle,idx,t,cache)
        if front and k!='clear':
            slide=-80*(1-smooth(t,0,2.45)) if k=='place' else 0
            s.add('Paper',move(SHIFT+slide,0,33.92)@np.diag([1,1,1.08,1])@move(0,0,-33.92))
            xoff=-4.2*(1-smooth(t,5.65,7.45)) if k=='p5' else (-4.2 if k=='place' else 0)
            high=29*(1-smooth(t,2.42,5.59)) if k=='place' else 0
            glass=move(-103+SHIFT+xoff,10.95,43.5+high)
            s.add('Panel',glass)
            s.add('Cables',move(SHIFT+xoff,0,high+.5))
            free=1-smooth(t,5.5,7.5) if k=='p7' else int(k in ('p5','place'))
            touch(s,xoff,high,free)
            if k=='test' and 2.87<t<3.55:
                s.add('Screen pulse',glass)
            if k in ('finish','open') or (k=='test' and t>=3.55):
                ink=move(SHIFT-105.64,10.95,45.17)
                s.add('Ink',ink)
                counter=min(5,int((t-3.98)/.77)+1) if k=='test' else 5
                if k!='test' or t>=3.98: s.add('Count'+str(counter),ink)
        if wire:
            self.closeups(s,idx,ends,t)
        else:
            self.lens(s,k,t,shot.n/FPS)
        return s


    def closeups(self,s,i,ends,t):
        a,b,j,k=ends
        w=self.wires[i]
        for side,lift,origin,v in ((0,j,a,LEFT),(1,k,b,RIGHT)):
            start=t-BEAT*side
            active=0<=start<BEAT
            glow=(.91+.08*sin(6*start))*(1-smooth(start,2.65,3.37)) if active else .37 if start<0 else 0
            if side==0 and i>=2:
                eye=(-1,0,1.14)
                s.view(origin+Z*6.70,eye,34,v,focus=origin,glow=glow)
            else:
                tag=w['end'] if side else w['source']
                sign=-1 if tag[0]=='L' else 1
                eye=(sign,-.06,1.52)
                if tag[0] in '+-': eye=(.28,-1,1.28)
                s.view(origin+Z*7.2,eye,28,v,up=Y,focus=origin,glow=glow)
        if i<2:
            s.view([61,6,37],[.8,-.09,1.45],145,INSET)
        else:
            s.view([14,4,46],[.027,-.76,1.55],215,INSET)

    def lens(self,s,k,t,seconds):
        p=smooth(t/seconds)
        def cam(center,eye,span,up=Z,**kwargs):
            s.view(center,eye,span,WIDE,up=up,**kwargs)
        if k in ('open','finish'):
            cam([-62,3,28],[-.13+.23*p,-.8,1.28],345-17*p)
        elif k=='align':
            cam([63,7,19],[.38+.46*p,-.86,1.46-.64*p],236-66*p)
        elif k=='hover':
            cam([57,25,16],[.08-.16*p,1.,.48],51-6*p)
        elif k=='seat':
            cam([60,0,14],[1.,-.38+.21*p,.39+.16*p],102-10*p)
        elif k=='check':
            cam([57,16-37*p,11],[.06,-.15,.99],87,up=Y)
        elif k=='rails':
            cam([65,3,22],[.47,-.63,1.76],202-6*p)
        elif k in ('usb','finalusb'):
            cam([57,32,14],[-.11+.19*p,-.51,1.4],76-7*p,up=Y)
        elif k=='select':
            q=smooth(t,2.86,5.91)
            cam([-33+9*q,-23+23*q,10],[-.01,-.54,1.],42+112*q,up=Y)
        elif k=='flip':
            cam([-23,0,21],[.24-.63*p,-.68,1.18],218)
        elif k=='edge':
            cam([AXIS+2.5,0,10],[-1,0,2.26-.87*p],69-4*p)
        elif k in ('orient','audit'):
            cam([13,0,37 if k=='audit' else 18],[-.1+.21*p,-.78,1.22],238-6*p)
        elif k=='turn':
            high=smooth(t,0,2.74)-smooth(t,4.15,7.8)
            cam([-15,0,38+31*high],[-.04+.24*p,-1,.65],292+47*high)
        elif k=='clear':
            cam([-54,0,26],[.6,-1.4,.44+.13*p],128-10*p)
        elif k=='place':
            cam([-143,6,45],[-.22+.19*p,-.68,1.26],229-20*p)
        elif k=='p5':
            cam([AF-29,10.55,44.8],[-.60+.36*p,-.39,1.27],56-5*p,up=Y)
        elif k=='p7':
            cam([AF-27,-15.9,45.6],[-.35+.21*p,-.59,1.15],45-3*p,up=Y)
        elif k=='test':
            cam([-163,11,44],[-.09+.06*p,-.19,1.],147-11*p,up=Y)
        else: raise ValueError(k)
