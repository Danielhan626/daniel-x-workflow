"""Local authored motion graphics: tennis recovery, 25.000 s, no footage or measured trajectories."""
from __future__ import annotations
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import math, os
import numpy as np

W,H,END=1280,720,25.0
J=(102,231,190)
G=(247,190,105)
C=(193,221,219)
I=(8,23,31)
WHITE=(240,246,238)
FAINT=(106,157,161)
FON=None
FONB=None
INDEX=0

def pick_font(value=None):
    opts=[value,os.environ.get('TENNIS_CJK_FONT'),
          '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
          '/System/Library/Fonts/PingFang.ttc','C:/Windows/Fonts/msyh.ttc']
    if value and not Path(value).is_file(): raise ValueError('specified CJK font does not exist')
    return next((x for x in opts if x and Path(x).is_file()),None)

@lru_cache(None)
def font(n,b=False,mono=False):
    return ImageFont.truetype(FONB if b else FON,n,index=INDEX if Path(FONB if b else FON).suffix.lower()=='.ttc' else 0)
def clamp(x):return min(1.,max(0.,float(x)))
def mix(a,b,u):return a+(b-a)*u
def smooth(x): x=clamp(x);return x*x*(3-2*x)
def ease(x): x=clamp(x);return 1-(1-x)**3
def beat(t,a,b):return smooth((t-a)/(b-a))
def alpha(col,op):return tuple(col)+(max(0,min(255,round(op))),)
def pointmix(p,q,u):return tuple(mix(a,b,u) for a,b in zip(p,q))
def length(p,q):return math.hypot(q[0]-p[0],q[1]-p[1])
def rr(d,box,col,r=12,outline=None):
    if box[2]>box[0] and box[3]>box[1]:d.rounded_rectangle(box,radius=r,fill=col,outline=outline,width=1)
def line(d,pts,col,w=2):
    q=[(round(x),round(y)) for x,y in pts]
    if len(q)>1:d.line(q,fill=col,width=max(1,round(w)),joint='curve')
def ctext(d,xy,s,n,col=WHITE,b=False,op=255,anchor='la',mono=False):
    if op>1:d.text(xy,s,font=font(n,b,mono),fill=alpha(col,op),anchor=anchor)
def dot(d,p,r,fill=None,outline=None,w=2):
    if r>0:d.ellipse((p[0]-r,p[1]-r,p[0]+r,p[1]+r),fill=fill,outline=outline,width=max(1,round(w)))
def arrow(d,p,q,col,a=230,w=2,n=13):
    line(d,[p,q],alpha(col,a),w)
    th=math.atan2(q[1]-p[1],q[0]-p[0])
    d.polygon([q,(q[0]-n*math.cos(th-.49),q[1]-n*math.sin(th-.49)),(q[0]-n*math.cos(th+.49),q[1]-n*math.sin(th+.49))],fill=alpha(col,a))
def dash(d,p,q,col,a=130,w=2,chunk=11,gap=8):
    ln=length(p,q);du=chunk/max(ln,.01); tick=0
    while tick<1:
        line(d,[pointmix(p,q,tick),pointmix(p,q,min(1,tick+du))],alpha(col,a),w)
        tick+=du+gap/max(ln,.01)

@lru_cache(maxsize=2)
def bg():
    y,x=np.mgrid[0:H,0:W].astype(np.float32)
    main=np.exp(-(((x-594)/600)**2+((y-289)/372)**2))*np.array([6,23,28],np.float32)[:,None,None]
    secondary=np.exp(-(((x-226)/267)**2+((y-141)/294)**2))*np.array([7,12,13],np.float32)[:,None,None]
    noise=np.random.default_rng(1129).normal(0,.9,(H,W)).astype(np.float32)
    a=(np.array([6,16,25],np.float32)[:,None,None]+main+secondary+noise).clip(0,255)
    return Image.fromarray(a.transpose(1,2,0).astype(np.uint8),'RGB').convert('RGBA')

# With dimensionless coordinates, court geometry and trajectories are explicitly schematic.
# Near-left recovery is illustrative only. No absolute real-world distances or optimal point.
FAR=(.71,.125)
DIAG=(.12,.693)
STRAIGHT=(.805,.925)
NEAR0=(.174,1.025)
NEAR1=(.454,1.025)
extend=(FAR[0]+(DIAG[0]-FAR[0])*(NEAR1[1]-FAR[1])/(DIAG[1]-FAR[1]),NEAR1[1])

class View:
    def __init__(self, cx=640, top=116, w=420, h=449, p=0., sway=0.):
        self.cx,self.top,self.w,self.h,self.p,self.sway=cx,top,w,h,p,sway
    def __call__(self,u,v=None):
        if v is None:u,v=u
        # Projective depth with camera easing; all lines, tokens and lanes share one map.
        denom=1+self.p*(1-v)*.64
        ww=self.w/denom
        y=self.top+self.h*(v/denom)
        dx=self.sway*(1-v)*(1-.45*self.p)
        return self.cx+(u-.5)*ww+dx,y
    def scale(self,v):return self.w/420/(1+.70*self.p*(1-v))

COURT=(
    (((-.105,0), (1.105,0)),2.3), (((-.105,1), (1.105,1)),2.8),
    (((-.105,0),(-.105,1)),2.2), (((1.105,0),(1.105,1)),2.2),
    (((0,0),(0,1)),2.25), (((1,0),(1,1)),2.25),
    (((0,.5),(1,.5)),2),
    (((0,.225),(1,.225)),1.9), (((0,.775),(1,.775)),1.9),
    (((.5,.225),(.5,.775)),1.7),
    (((.5,0),(.5,.016)),1.9), (((.5,.984),(.5,1)),1.9),
)

def atmospheric(d,v,t,opacity=1):
    # Shallow atmospheric plan on a second depth layer, converging during camera release.
    d0=clamp(opacity)
    for y in (-.12,.12,.36,.60,.84,1.08):
        a=v(-.43,y); b=v(1.43,y)
        line(d,[a,b],alpha((74,135,143),d0*(16+14*v.p)),1)
    for x in (-.31,-.12,.07,.26,.45,.64,.83,1.02,1.21):
        a=v(x,-.13); b=v(x,1.07)
        line(d,[a,b],alpha((78,136,144),d0*(13+14*v.p)),1)
    for x in (-.31,.07,.45,.83,1.21):
        for y in (-.12,.36,.84):
            px,py=v(x,y);a=d0*(23+10*math.sin(t*.45+x*6+y*7));dot(d,(px,py),1.55,alpha((150,200,202),a))

def court(d,v,t,op=1):
    o=clamp(op); k=v.w/420
    pl=lambda ps:[v(p) for p in ps]
    under=pl([(-.212,-.061),(1.212,-.061),(1.212,1.055),(-.212,1.055)])
    d.polygon([(x,y+4+6*v.p) for x,y in under],fill=alpha((2,9,16),155*o))
    d.polygon(under,fill=alpha((16,48,54),225*o))
    d.polygon(pl([(-.105,0),(1.105,0),(1.105,1),(-.105,1)]),fill=alpha((19,65,69),225*o))
    d.polygon(pl([(0,0),(1,0),(1,.5),(0,.5)]),fill=alpha((27,85,96),186*o))
    d.polygon(pl([(0,.5),(1,.5),(1,1),(0,1)]),fill=alpha((33,95,103),154*o))
    for seq,sw in COURT:
        a,b=pl(seq)
        line(d,[(a[0],a[1]+2),(b[0],b[1]+2)],alpha((3,14,22),190*o),(sw+2.6)*k)
        line(d,[a,b],alpha((185,218,217),o*(174+35*(seq[0][1] in (0,1)))),sw*k)
    # Net elevation lowers but never detaches from the mapped court.
    a,b=v(-.126,.5),v(1.126,.5); rise=max(2,9*v.p+2*k)
    d.polygon([(a[0],a[1]),(b[0],b[1]),(b[0],b[1]-rise),(a[0],a[1]-rise)],fill=alpha((109,167,167),o*(35+73*v.p)))
    line(d,[(a[0],a[1]-rise),(b[0],b[1]-rise)],alpha((202,222,217),o*204),2*k)
    for p in ((-.126,.5),(1.126,.5)):
        at=v(p);dot(d,(at[0],at[1]-rise*.6),max(1,3*k),alpha((201,222,218),211*o))
    # Measured-looking strokes but deliberately label-free: not a data plot.
    for p,sx,sy in (((-.155,-.035),1,1),((1.155,-.035),-1,1),((-.155,1.035),1,-1),((1.155,1.035),-1,-1)):
        at=v(p); line(d,[(at[0]+sx*9,at[1]),at,(at[0],at[1]+sy*9)],alpha(J,87*o),1.6*k)

def marker(d,v,p,col,t,gain=1,mode='player',pulsephase=0):
    o=clamp(gain);xx,yy=v(p);k=v.scale(p[1]); rr0=max(3.5,12*k); rr1=rr0*1.56
    # Human shape stylizes continuously into plan token; planar footprints stay tied to feet.
    dot(d,(xx+2*k,yy+3*k),rr1,alpha((3,18,20),154*o))
    phase=(t*.89+pulsephase)%1
    if mode=='target':
        for m in range(3):
            an=(m*2*math.pi/3)+t*.11
            pp=[(xx+math.cos(an)*rr1,yy+math.sin(an)*rr1),
                (xx+math.cos(an+.36)*rr1,yy+math.sin(an+.36)*rr1)]
            line(d,pp,alpha(col,109*o),2)
        dot(d,(xx,yy),rr0*.44,alpha(col,116*o))
        return
    if mode=='cue':
        dot(d,(xx,yy),rr0*.55,alpha(col,235*o))
        dot(d,(xx,yy),rr0*1.12,outline=alpha(col,175*o),w=2)
        dot(d,(xx,yy),rr0*(1.12+phase*.9),outline=alpha(col,(1-phase)*55*o),w=2)
        return
    if v.p>.12:
        rise=v.p*25*k
        line(d,[(xx,yy),(xx,yy-rise)],alpha(col,190*o),(3+5*v.p)*k)
        dot(d,(xx,yy-rise),rr0*(.31+.11*v.p),alpha(col,245*o))
        line(d,[(xx-rr0*.40,yy-rise*.44),(xx,yy-rise*.63),(xx+rr0*.62,yy-rise*.35)],alpha(col,199*o),max(1,2.8*k))
    else:
        dot(d,(xx,yy),rr0*.83,alpha((18,51,54),int(236*o)),alpha(col,238*o),max(1,2*k))
        dot(d,(xx,yy),rr0*.40,alpha(col,238*o))
    dot(d,(xx,yy),rr0*1.26,outline=alpha(col,85*o),w=1)
    dot(d,(xx,yy),rr0*(1.35+phase*.69),outline=alpha(col,(1-phase)*44*o),w=1)

def wedge(d,v,quantity,op=1,extension=True,lab=False):
    o=clamp(op);z=clamp(quantity)
    a=v(FAR);bx=v(DIAG);cx=v(STRAIGHT)
    u1=ease(z/.72);u2=ease((z-.28)/.72)
    p=pointmix(a,bx,u1);q=pointmix(a,cx,u2)
    d.polygon([a,p,q],fill=alpha(G,(27*z)*o))
    # Two rays, each with a darker edge and gold illuminated core.
    for tip,end0,u in ((p,bx,u1),(q,cx,u2)):
        line(d,[a,tip],alpha((222,142,58),67*o),8*v.w/420)
        line(d,[a,tip],alpha(G,226*o),2.4*v.w/420)
        if o>.07 and .025<u<.985:
            dot(d,tip,max(2.6,5*v.w/420),alpha(G,202*o))
            dot(d,tip,max(3.1,8*v.w/420),outline=alpha(G,70*o),w=2)
        if u>.96:
            dot(d,end0,max(2.6,4*v.w/420),None,alpha(G,182*o),2)
    if z>.98 and extension:
        dash(d,bx,v(extend),G,119*o,1.7,5.5,5)
    if z>.75:
        # The angle is visually delimited near the shared origin; no degree shown.
        pp=pointmix(a,bx,.20*z);qq=pointmix(a,cx,.16*z)
        mid=((pp[0]+qq[0])/2,(pp[1]+qq[1])/2+7)
        line(d,[pp,mid,qq],alpha(G,158*o),2)
    if lab and z>.94:
        ctext(d,(bx[0]-12,bx[1]-20),'斜线',20,G,True,190*o,'ra')
        ctext(d,(cx[0]+13,cx[1]-20),'直线',20,G,True,190*o)

def travel(d,v,f,op=1):
    u=clamp(f);o=clamp(op);start=v(NEAR0);finish=v(NEAR1)
    at=pointmix(start,finish,u)
    ghost=pointmix(start,finish,min(1,u+.14))
    d.ellipse((start[0]-8,start[1]-8,start[0]+8,start[1]+8),outline=alpha(J,85*o),width=2)
    if u>0.025:
        line(d,[(start[0],start[1]+2),(at[0],at[1]+2)],alpha(J,69*o),7)
        arrow(d,start,ghost,J,201*o,2.8,12)
    for i in (0.28,0.68):
        if u>=i:
            step=pointmix(start,finish,i)
            for dx,dy in ((-2,3),(3,-3)):
                dot(d,(step[0]+dx,step[1]+dy),2.1,alpha(J,127*o))
    return pointmix(NEAR0,NEAR1,u)

def setup(d,t):
    ctext(d,(59,42),'战术视角',27,WHITE,True,224)
    line(d,[(60,84),(125,84)],alpha(J,193),2)
    ctext(d,(59,96),'接发后的回位',17,C,False,172)
    rr(d,(972,46,1220,84),alpha(I,212),9,alpha((72,125,134),132))
    dot(d,(989,65),3.1,alpha(G,240))
    ctext(d,(1004,53),'战术示意 · 非实测球路',18,C,True,218)
    # Progress index is an animated editorial accent, not a measurement.
    line(d,[(60,130),(195,130)],alpha((94,145,149),80),1)
    prog=min(1,t/25)
    line(d,[(60,130),(60+(135*prog),130)],alpha(J,146),2)
    for x in (60,82,114,149,176,195):line(d,[(x,135),(x,140)],alpha(C,56),1)

def note(d,t,x,y,number,first,second,c=J,on=1):
    o=clamp(on)
    if o<.006:return
    x+=mix(-12,0,ease(o))
    ctext(d,(x,y),number,18,c,True,235*o)
    ctext(d,(x,y+31),first,32,WHITE,True,255*o)
    ctext(d,(x,y+80),second,19,C,False,210*o)
    line(d,[(x,y+117),(x+45*o,y+117)],alpha(c,180*o),2)
    
def split_plate(d,t,v,which,o=1):
    op=clamp(o); number='A' if which==0 else 'B'
    shift=(-294 if which==0 else 294)
    cx=v.cx
    box=(cx-219,133,cx+219,583)
    rr(d,box,alpha((8,26,35),181*op),15,alpha((62,119,123),153*op))
    ctext(d,(cx-194,158),number,18,G if which==0 else J,True,230*op,mono=True)
    ctext(d,(cx-164,151),'停在边上' if which==0 else '向内回两步',28,WHITE,True,244*op)
    line(d,[(cx-195,193),(cx+195,193)],alpha(FAINT,89*op),1)
    court(d,v,t,op)
    wedge(d,v,1,op*.82,True,False)
    marker(d,v,FAR,G,t,op,'cue')
    p=NEAR0
    if which:
        p=travel(d,v,1,op*.7)
    else:
        t0=v(NEAR0);s0=v(NEAR1)
        dash(d,t0,s0,G,126*op,1.3,4,6)
    marker(d,v,p,J,t,op,'player',.5)
    # Project each start and the SAME straight-line reply scenario to a shared comparison rail.
    # This horizontal gap is illustration only, never an exact route/distance or recommended point.
    reveal=beat(t,17.32+(0.32 if which else 0),17.95+(0.32 if which else 0))
    o=op*reveal
    p0=v(p);other=v(STRAIGHT)
    rail_y=v(0,1.122)[1]
    u=(p0[0],rail_y); targ=(other[0],rail_y)
    q=pointmix(u,targ,reveal)
    shade=J if which else G
    if o>.015:
        dash(d,p0,u,shade,148*o,1.4,4.2,5)
        dash(d,other,targ,G,154*o,1.4,4.2,5)
        line(d,[u,q],alpha(shade,196*o),4)
        line(d,[(u[0],rail_y-6),(u[0],rail_y+6)],alpha(shade,202*o),2)
        line(d,[(q[0],rail_y-6),(q[0],rail_y+6)],alpha(shade,202*o),2)
        pulse=.55+.45*math.sin(t*5.8)**2
        dot(d,other,4.2,alpha(G,164*o*min(1,.4+pulse)),alpha(G,228*o),2)
        ctext(d,((u[0]+targ[0])/2,566),'同一侧 · 路更短' if which else '同一侧 · 要多跑',19,shade,True,227*o,'mm')
    
def frame(t,size=(1280,720)):
    """t in local animation seconds, returns PIL RGB. 25.000 s planned. Lower y>=615 clean."""
    t=max(0.,min(24.9999,float(t)))
    im=bg().copy()
    d=ImageDraw.Draw(im,'RGBA')
    cam=1-beat(t,.32,4)
    endcam=beat(t,22.1,24.82)
    cam=max(cam,.72*endcam)
    width=mix(420,742,cam); top=mix(113,193,cam); height=mix(443,372,cam)
    v=View(640+6*math.sin(.62*t)*(cam+.08),top,width,height,cam,-19*cam+4*cam*math.sin(.63*t+.4))
    # Gentle atmospheric view remains through cuts.
    atmospheric(d,v,t,1-.73*beat(t,16.5,17.25)*(1-beat(t,21.15,21.85)))
    split=beat(t,16.50,17.34)*(1-beat(t,20.88,21.78))
    show_main=1-split
    main=Image.new('RGBA',(W,H))
    md=ImageDraw.Draw(main)
    if show_main>.005:
        court(md,v,t,show_main)
        pulse=(math.sin(t*2.2)+1)*.5
        if t<4.15:
            o=1-beat(t,3.02,4.12)
            line(md,[v(-.145,1.018),v(1.145,1.018)],alpha(J,132*show_main*o),3.6)
            marker(md,v,NEAR0,J,t,.85*show_main,'player',.55)
            first_opp=pointmix((.50,-.023),FAR,beat(t,1.15,3.80))
            marker(md,v,first_opp,G,t,.86*show_main,'cue')
            if 1.16<t<3.81:
                dash(md,v(.50,-.023),v(first_opp),G,94*show_main,2,6,5)
            note(md,t,60,245,'01  /  换个角度','先看站位','回位看的是下一拍',J,.72+.28*beat(t,1.2,2.1))
        else:
            age=beat(t,4.05,4.92)
            o=show_main
            wedge_q=clamp((t-4.92)/2.48)
            # Preserve common opponent and court. During rewind only old object's route softens.
            rewind=beat(t,9.55,10.16)*(1-beat(t,10.6,10.98))
            f=ease((t-11.25)/1.59)
            final=beat(t,21.7,23.45)
            near=NEAR0
            motion_op=beat(t,10.98,11.24)*(1-endcam*.75)
            if motion_op>.005:
                near=travel(md,v,f,motion_op*o)
            wedge(md,v,wedge_q,age*(1-.55*rewind)*(1-.74*endcam)*o,True,7.3<t<16.34)
            marker(md,v,FAR,G,t,age*o*(1-.45*endcam),'cue')
            marker(md,v,near,J,t,o,'player',.22)
            if 6.5<t<10.6:
                h=beat(t,6.5,7.16)*(1-beat(t,9.8,10.17))*o
                p=v(NEAR0);q=v(NEAR1)
                dash(md,p,q,G,124*h,1.65,6,6)
                if h>.25: marker(md,v,NEAR1,J,t,h*.74,'target')
            A=beat(t,4.12,4.68)*(1-beat(t,9.62,10.15))*o
            B=beat(t,10.24,10.94)*(1-beat(t,16.1,16.62))*o
            C0=beat(t,21.65,22.35)*(1-.61*beat(t,24.11,24.92))*o
            note(md,t,60,242,'A  /  留在边上','只顾眼前一拍','另一条回球线会打开',G,A)
            note(md,t,60,242,'B  /  向内回位','多回两步','下一拍更好接',J,B)
            note(md,t,60,242,'03  /  回到比赛','先读对手','再找能覆盖的位置',J,C0)
            if 7.8<t<16.4:
                e=beat(t,7.8,8.44)*(1-beat(t,15.95,16.38))*o
                ctext(md,(1016,274),'同一个击球点',22,WHITE,True,225*e)
                ctext(md,(1016,312),'对手仍有两条线',18,C,False,190*e)
                line(md,[(1016,349),(1062,349)],alpha(G,200*e),2)
    im=Image.alpha_composite(im,main)
    if split>.005:
        spl=Image.new('RGBA',(W,H)); sd=ImageDraw.Draw(spl)
        # The left is the prior state and the right inherited state; positions animate out of the same court.
        grow=ease(split)
        p1=View(mix(640,355,grow),mix(113,210,grow),mix(420,245,grow),mix(443,306,grow),0,0)
        p2=View(mix(640,925,grow),mix(113,210,grow),mix(420,245,grow),mix(443,306,grow),0,0)
        split_plate(sd,t,p1,0,split)
        split_plate(sd,t,p2,1,split)
        line(sd,[(640,217),(640,558)],alpha(FAINT,125*split),1)
        ctext(sd,(640,105),'同样两种回球方向，比较站位',23,WHITE,True,224*split,'ma')
        im=Image.alpha_composite(im,spl)
    hud=Image.new('RGBA',(W,H)); hd=ImageDraw.Draw(hud);setup(hd,t)
    # Lower safe region (y >= 615) has only the background for external subtitles.
    im=Image.alpha_composite(im,hud).convert('RGB')
    if tuple(size)!=(W,H):im=im.resize(tuple(size),Image.Resampling.LANCZOS)
    return im


if __name__ == '__main__':
    import argparse
    import subprocess as sp
    import tempfile
    pa=argparse.ArgumentParser(description='Offline tennis recovery diagram (no video input or tracking).')
    pa.add_argument('output',type=Path); pa.add_argument('--contact',action='store_true')
    pa.add_argument('--frame',type=float); pa.add_argument('--font'); pa.add_argument('--bold-font')
    pa.add_argument('--font-index',type=int)
    args=pa.parse_args()
    FON=pick_font(args.font)
    if not FON:pa.error('provide a local Simplified Chinese font with --font; no fonts are downloaded')
    auto_bold=str(Path(FON).with_name(Path(FON).name.replace('-Regular','-Bold')))
    FONB=(args.bold_font or (auto_bold if Path(auto_bold).is_file() else FON))
    INDEX=args.font_index if args.font_index is not None else (2 if 'NotoSansCJK' in FON and FON.endswith('.ttc') else 0)
    try:
        font(26);font(26,True)
    except OSError as e:pa.error('Chinese font cannot be loaded: '+str(e))
    dest=args.output.resolve()
    if dest.exists():pa.error('will not overwrite existing output')
    dest.parent.mkdir(parents=True,exist_ok=True)
    if args.contact and args.frame is not None:pa.error('choose --contact or --frame, not both')
    if args.contact:
        times=[.2,1.55,3.85,6.5,8.4,10.18,12.1,15.25,17.75,20.0,23.05,24.9]
        q=Image.new('RGB',(1280,4*262),'#091c26');d=ImageDraw.Draw(q)
        for j,t in enumerate(times):
            x=(j%3)*426;y=(j//3)*262
            q.paste(frame(t,(426,240)),(x,y+21));ctext(d,(x+7,y+2),f'{t:05.2f}',13,C,False,255,mono=True)
        q.save(dest);raise SystemExit(0)
    if args.frame is not None:
        if not 0 <= args.frame < 25:pa.error('frame time must be from 0 up to but not including 25 seconds')
        frame(args.frame,(1280,720)).save(dest);raise SystemExit(0)
    if dest.suffix.lower()!='.mp4':pa.error('animated output must be MP4')
    with tempfile.TemporaryDirectory(dir=dest.parent,prefix='.diagram-') as td:
        tmp=Path(td)/'diagram.mp4'
        ff=sp.Popen(['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-f','rawvideo','-pixel_format','rgb24',
                  '-video_size','1280x720','-framerate','30','-i','pipe:0','-an','-c:v','libx264','-preset','veryfast',
                  '-crf','18','-pix_fmt','yuv420p','-threads','3','-movflags','+faststart',str(tmp)],stdin=sp.PIPE)
        try:
            for k in range(750):ff.stdin.write(frame(k/30,(1280,720)).tobytes())
            ff.stdin.close()
            if ff.wait()!=0:raise RuntimeError('FFmpeg encode failed')
        except BaseException:
            ff.kill();ff.wait();raise
        tmp.replace(dest)
    print(dest)
