"""Launcher pose and emblem geometry; QML uses the same bounded equations."""
from math import acos, cos, pi, sin

OPEN_MS=520
CLOSE_MS=420
EMBLEMS=('hilal','hilal-yildiz','ters-hilal','turk-bayragi')

def smooth_phase(t):
    t=max(0.,min(1.,t))
    return t*t*(3-2*t)

def launcher_pose(style,phase):
    t=max(0.,min(1.,phase)); e=smooth_phase(t)
    mix=smooth_phase((t-.08)/.84); pulse=sin(pi*e)
    tilt={'pars-iris':72,'pars-compass':-48,'pars-prism':14,'ters-hilal':-14,'turk-bayragi':0}.get(style,11)
    return dict(originalOpacity=1-mix,glyphOpacity=mix,originalScale=1-.14*e,
                originalRotation=-9*e,glyphScale=.78+.22*e+.055*pulse*pulse,
                glyphRotation=tilt*(1-e))

def crescent_points(cx,cy,r,inner,offset,reverse=False):
    x=(r*r-inner*inner+offset*offset)/(2*offset)
    a=acos(x/r); b=acos((x-offset)/inner); sign=-1 if reverse else 1
    points=[]
    for i in range(65):
        angle=-a-(2*pi-2*a)*i/64
        points.append([cx+sign*r*cos(angle),cy+r*sin(angle)])
    for j in range(1,49):
        angle=b+(2*pi-2*b)*j/48
        points.append([cx+sign*(offset+inner*cos(angle)),cy+inner*sin(angle)])
    return points

def star_points(cx,cy,r):
    return [[cx+(r*.3819660112501051 if i%2 else r)*cos(pi+i*pi/5),
             cy+(r*.3819660112501051 if i%2 else r)*sin(pi+i*pi/5)] for i in range(10)]

def emblem_geometry(style):
    if style=='hilal':return dict(crescent=crescent_points(50,50,37,29,15),star=[],flag=[])
    if style=='ters-hilal':return dict(crescent=crescent_points(50,50,37,29,15,True),star=[],flag=[])
    if style=='hilal-yildiz':return dict(crescent=crescent_points(39,50,31,25,10),star=star_points(73,50,13),flag=[])
    if style=='turk-bayragi':
        h=88/1.5; x=6; y=50-h/2
        return dict(crescent=crescent_points(x+.5*h,50,.25*h,.2*h,h/16),star=star_points(x+.9375*h,50,.125*h),flag=[x,y,88,h])
    return None
