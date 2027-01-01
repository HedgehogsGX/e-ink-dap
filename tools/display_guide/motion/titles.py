"""Draw the original on-screen type and the small pin locators, in screen space."""
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont
from render import WIDTH, HEIGHT
from sequence import BEAT, INSET

PAPER='#f8fbfa'
INK='#102e3c'
TEAL='#00695f'
MUTED='#47616b'
GREY='#e3eeef'
YELLOW='#ffc042'
WHITE='#ffffff'
RUBY='#a3321b'
GREEN='#0d705e'

@lru_cache(None)
def font(size,style):
    family,face={'title':('Avenir Next',0),'demi':('Avenir Next',2),
                 'body':('Avenir Next',5),'code':('Menlo',1)}[style]
    return ImageFont.truetype('/System/Library/Fonts/'+family+'.ttc',size,index=face)

def flag(shot,cue):
    k=shot.key
    if k=='open': return 'POWER OFF'
    if k=='usb': return ['NATIVE USB','USB CONNECTED','UNPLUG USB'][cue]
    if k=='finalusb': return ['CHECK 3.3 V','NATIVE USB'][cue]
    if k in ('test','finish'): return 'USB CONNECTED'
    if k=='rails': return 'NO 5 V'
    return 'USB UNPLUGGED'

def block(k):
    if k=='open': return 'PHASE 1'
    if k in ('align','hover','seat','check'): return 'DEVKITC'
    if k in ('rails','usb'): return 'POWER'
    if k in ('select','flip','edge','orient','audit','turn','clear'): return 'FTS02'
    if k in ('place','p5','p7'): return 'RIBBONS'
    return 'TESTS'

class Overlay:
    def __init__(self,wires):
        self.wires=wires
        self.key=None

    def text(self,x,y,value,px,col=INK,style='demi',anchor='lm',limit=0):
        value=str(value)
        f=font(px,style)
        if limit:
            while self.d.textlength(value,font=f)>limit:
                px-=1
                f=font(px,style)
        self.d.text((x,y),value,font=f,fill=col,anchor=anchor)

    def rect(self,box,fill,r=0,outline=None,width=1):
        self.d.rounded_rectangle(box,r,fill=fill,outline=outline,width=width)

    def header(self,sh,cue):
        d=self.d
        self.rect((0,0,1919,99),PAPER)
        if sh.wire!=-1:
            self.rect((42,20,255,79),INK,9)
            self.text(148,51,f'LEAD {sh.wire+1:02} / 15',24,WHITE,'code','mm')
            # An insulation sample is independent of the signal name and wire number.
            shade=self.wires[sh.wire]['color']
            self.rect((290,37,363,62),shade,13)
            self.text(389,50,sh.name,45,INK,'title')
            length='10 cm' if sh.wire<2 else '20 cm'
            self.text(1424,51,length+'   ·   male to male',28,MUTED,'demi','rm')
        else:
            self.rect((42,20,255,79),TEAL,9)
            self.text(148,51,block(sh.key),27,WHITE,'code','mm')
            self.text(295,50,sh.name,45,INK,'title',limit=1170)
        label=flag(sh,cue)
        off=label in ('USB UNPLUGGED','POWER OFF','NO 5 V','CHECK 3.3 V','UNPLUG USB')
        col=RUBY if off else TEAL
        self.rect((1475,20,1877,79),'#fae8df' if off else '#d7f0e6',9)
        x,y=1512,49
        d.line([(x-12,y),(x-5,y),(x-5,y+7),(x+6,y+7),(x+6,y-7),(x-5,y-7),(x-5,y)],fill=col,width=4)
        d.line([(x+6,y-3),(x+13,y-3),(x+13,y+3),(x+6,y+3)],fill=col,width=3)
        if off:
            d.line([(x-12,y+15),(x+14,y-15)],fill=col,width=4)
        self.text(1702,51,label,26,col,'code','mm')

    def panel_header(self,x,side,mode,main,extra):
        active=mode=='active'
        done=mode=='done'
        bg=TEAL if active else ('#d7eee6' if done else GREY)
        fg=WHITE if active else INK
        self.rect((x,100,x+959,186),bg)
        cx=x+65
        self.d.ellipse((cx-26,117,cx+26,169),fill=YELLOW if active else (TEAL if done else WHITE))
        if done:
            self.d.line([(cx-12,143),(cx-3,152),(cx+14,133)],fill=WHITE,width=6,joint='curve')
        else:
            self.text(cx,144,side+1,30,INK,'title','mm')
        self.text(x+112,144,main,37,fg,'title',limit=537)
        self.text(x+922,144,extra,29,fg,'demi','rm',limit=265)

    def p1(self,w,i):
        self.text(37,857,'Inner',24,MUTED)
        self.text(37,899,'Edge',24,MUTED)
        taken={lead['n'] for lead in self.wires[2:i]}
        for n in range(1,41):
            x=664-28*((n-1)//2)
            y=899 if n%2 else 857
            selected=n==w['n']
            fill=YELLOW if selected else TEAL if n in taken else '#e3ebee'
            self.rect((x-13,y-17,x+13,y+17),fill,4)
            col=INK if selected else WHITE if n in taken else MUTED
            if n in (2,4): col=RUBY
            self.text(x,y+1,n,19 if selected else 17,col,'code','mm')

    def board(self,tag,x,i):
        n=int(tag[1:])
        taken={w['end'] for w in self.wires[:i]}
        if tag[0] in '+-':
            positive=tag[0]=='+'
            col='#b82d28' if positive else '#145a99'
            self.text(x+37,861,'From USB end',25,INK,'demi')
            self.text(x+37,898,'Rail holes 1–5',23,MUTED,'body')
            for j in range(1,6):
                xx=x+264+(j-1)*84
                fill=YELLOW if j==n else TEAL if tag[0]+str(j) in taken else GREY
                self.rect((xx-29,851,xx+29,906),fill,7)
                self.text(xx,880,j,27,WHITE if fill==TEAL else INK,'code','mm')
            self.rect((x+231,916,x+630,921),col,2)
        else:
            self.text(x+34,858,'USB',22,MUTED,'code')
            self.text(x+34,898,'Row',22,INK,'demi')
            for j in range(1,23):
                xx=x+112+27*(j-1)
                value=tag[0]+str(j)
                used=value in taken or (value=='L1' and i>=2) or (value=='R22' and i>=1)
                if j==n: self.rect((xx-13,841,xx+13,914),YELLOW,5)
                self.rect((xx-8,850,xx+8,866),INK if j==n else TEAL if used else '#b5c9cc',3)
                self.text(xx,894,j,18 if j==n else 17,INK if j==n else MUTED,'code','mm')

    def split(self,sh,stage):
        i=sh.wire
        w=self.wires[i]
        tag=w['end']
        mode1='active' if stage==0 else 'done'
        mode2='next' if stage<2 else ('active' if stage==2 else 'done')
        if i<2:
            self.panel_header(0,0,mode1,'ESP32-S3   ·   '+w['label'],['Right   /   R22','Left   /   L1'][i])
        else:
            col=(w['n']+1)//2
            row='Edge' if w['n']%2 else 'Inner'
            self.panel_header(0,0,mode1,'FTS02   ·   Pin '+str(w['n']),f'{row}   /   Col {col}')
        if tag[0] in '+-':
            main='Red + rail   ·   3V3' if tag[0]=='+' else 'Blue − rail   ·   GND'
            extra='Hole '+tag[1:]
        else:
            main='ESP32-S3   ·   GPIO '+w['pin']
            extra=('Right' if tag[0]=='R' else 'Left')+'   /   '+tag
        self.panel_header(960,1,mode2,main,extra)
        self.rect((957,100,962,659),PAPER)
        self.rect((0,822,718,933),PAPER)
        self.rect((1201,822,1919,933),PAPER)
        self.rect((0,817,718,821),TEAL if mode1=='active' else GREY)
        self.rect((1201,817,1919,821),TEAL if mode2=='active' else GREY)
        if i<2: self.board(w['source'],0,i)
        else: self.p1(w,i)
        self.board(tag,1201,i)
        x,y,b,h=INSET
        self.rect((x-6,y-6,x+b+5,y+h+5),None,0,PAPER,6)

    def first_row(self,view):
        # Follow the two alignment holes throughout the USB-end camera move.
        mat=view[:16].reshape(4,4).T
        vx,vy,w,h=view[-4:]
        for x,label in ((57-11.43,'b1'),(57+11.43,'i1')):
            u,v=(mat @ [x,25.4,10.24,1])[:2]
            px,py=round(vx+w*(1+u)/2),round(vy+h*(1-v)/2)
            self.d.line((px,py+22,px,847),fill=INK,width=5)
            self.rect((px-56,842,px+56,906),INK,10)
            self.text(px,874,label,36,YELLOW,'code','mm')

    def draw(self,sh,t,scene):
        cue=sh.cue(t)
        stage=sum(t>=b for b in (3.38,BEAT,BEAT+3.38)) if sh.wire>=0 else 0
        key=(sh.key,cue,stage,t if sh.key=='hover' else None)
        if self.key==key: return None
        self.key=key
        frame=Image.new('RGBA',(WIDTH,HEIGHT))
        self.d=ImageDraw.Draw(frame)
        self.header(sh,cue)
        if sh.key=='hover': self.first_row(scene.views[0])
        if sh.wire>=0: self.split(sh,stage)
        self.rect((0,934,1919,1079),INK)
        self.text(960,1007,sh.captions[cue][1],44,WHITE,'demi','mm',limit=1800)
        return frame.tobytes()
