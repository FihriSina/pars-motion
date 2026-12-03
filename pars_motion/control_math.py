"""Pure Control Station icon geometry, matching the approved Icon Lab and QML."""
import math

DURATIONS = {'magnet':460,'cascade':520,'orbit':580,'fold':560,'aperture':620,'signal':600,'reference':400}
W,H,C=44.0832,16.2688,32
D=(W-H)/2
K=H*.375

def clamp(x):return max(0,min(1,x))
def cubic(x):return 4*x*x*x if x<.5 else 1-(-2*x+2)**3/2
def smooth(x):
    x=clamp(x);return x*x*(3-2*x)
def sub(p,a,b):return clamp((p-a)/(b-a))
def geometry(style,p,i):
    p=clamp(p); Y=20.1952 if i==0 else 43.8112
    direction=1 if i==0 else -1
    t=cubic(p);tilt=dy=trace=lead=tick=0;scale=1;width=W;height=H
    pulse=0 if p in (0,1) else math.sin(math.pi*p)
    if style=='cascade':t=smooth(sub(p,0,.73)) if i==0 else smooth(sub(p,.27,1))
    if style=='magnet':
        q=sub(p,0,.73);t=1-(1-q)**3
        if p>.73:
            f=sub(p,.73,1);t=1+.10*math.sin(math.pi*f)*(1-f)**1.1
        scale=1-.12*math.sin(math.pi*sub(p,0,.40))**2+.09*math.sin(math.pi*sub(p,.63,1))
        height=H*(1-.11*pulse);tick=.7*math.sin(math.pi*sub(p,.70,1))
    if style=='orbit':t=smooth(p);dy=(-1 if i==0 else 1)*5*math.sin(math.pi*t);scale=1-.055*pulse
    if style=='fold':t=smooth(sub(p,.12,.88));tilt=(-1 if i==0 else 1)*15*pulse**1.05;scale=1-.04*pulse
    if style=='aperture':width=W-15*pulse;t=smooth(sub(p,.24,.76));height=H*(1-.12*pulse);dy=direction*1.8*pulse;scale=1-.11*pulse
    if style=='signal':
        phase=sub(p,0 if i==0 else .16,.82 if i==0 else 1);t=smooth(sub(phase,.23,.93));lead=smooth(sub(phase,0,.67));trace=.9*math.sin(math.pi*phase);tick=.72*math.sin(math.pi*sub(phase,.04,.85))
    if p in (0,1):t=p;dy=trace=tick=0;scale=1
    gap=(width-height)/2;start=C-direction*D;head=start+direction*2*D*lead
    return dict(x=C+direction*gap*(2*t-1),y=Y+dy,tilt=tilt,width=width,height=height,scale=scale,trace=trace,lead=lead,tick=tick,dir=direction,t=t,head=head,start=start)
