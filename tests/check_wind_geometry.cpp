// Dependency-free test of the actual C++ geometry used by the KWin effect.
#include "../pars_motion/wind_native/wind_geometry.h"
#include <cassert>
#include <iostream>
int main(){
    int samples=0;
    for(double w:{320.,800.,1366.,1920.,2560.,3840.,7680.})for(double h:{240.,600.,768.,1080.,1440.,2160.})for(double x:{-3840.,0.,1920.}){
        auto a=ParsWind::center(x,-1080,w,h);
        assert(a.x>=x+w/3.&&a.x+a.w<=x+2*w/3.+1e-8);
        assert(a.y>=-1080+h/3.&&a.y+a.h<=-1080+2*h/3.+1e-8);
        assert(a.w<=300&&a.h<=145);
        for(int style=0;style<3;style++)for(int step=0;step<=100;step++){
            double p=step/100.;auto right=ParsWind::strokes(p,.65,1,style),left=ParsWind::strokes(p,.65,-1,style);
            for(int k=0;k<5;k++){
                auto r=right[k],l=left[k];assert(r.x>=0&&r.x+r.w<=1.00001);assert(l.x>=0&&l.x+l.w<=1.00001);assert(r.y>=0&&r.y+r.h<=1.00001);assert(r.opacity>=0&&r.opacity<=.65);assert(std::abs(l.x+r.x+r.w-1)<1e-8);assert(std::abs(l.opacity-r.opacity)<1e-8);
                samples++;
            }
        }
    }
    std::cout<<samples<<" wind geometry samples passed\n";
}
