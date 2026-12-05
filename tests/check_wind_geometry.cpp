// Dependency-free test of the production C++ geometry used by the KWin effect.
#include "../pars_motion/wind_native/wind_geometry.h"
#include <cassert>
#include <iostream>
#include <limits>
int main(){
    long long samples=0,areas=0;
    for(double w:{320.,800.,1366.5,1920.,2560.,3840.,7680.,240.25})for(double h:{240.,600.,768.25,1080.,1440.,2160.,3840.})for(double x:{-3840.,-1279.5,0.,1920.})for(double y:{-1080.5,0.}){
        auto old=ParsWind::center(x,y,w,h);
        assert(old.x>=x+w/3.&&old.x+old.w<=x+2*w/3.+1e-8);
        assert(old.y>=y+h/3.&&old.y+old.h<=y+2*h/3.+1e-8);
        for(int pos=1;pos<=9;++pos)for(bool small:{false,true}){
            auto a=ParsWind::area(x,y,w,h,pos,small);++areas;
            int row=(pos-1)/3,col=(pos-1)%3;
            double lx=x+col*w/3.,rx=lx+w/3.,ty=y+row*h/3.,by=ty+h/3.;
            assert(a.x>=lx&&a.x+a.w<=rx+1e-8&&a.y>=ty&&a.y+a.h<=by+1e-8);
            assert(std::floor(a.x)>=lx&&std::ceil(a.x+a.w)<=rx+1e-8&&std::floor(a.y)>=ty&&std::ceil(a.y+a.h)<=by+1e-8);
            assert(std::abs(a.x+a.w/2-(lx+rx)/2)<1e-8&&std::abs(a.y+a.h/2-(ty+by)/2)<1e-8);
            assert(a.w<=(small?210.:300.)&&a.h<=(small?100.:145.));
            assert(a.w<=w/3.*.84+1e-8&&a.h<=h/3.*.84+1e-8);
            for(int style=0;style<ParsWind::StyleCount;style++)for(int step=0;step<=100;step++)for(double strength:{.15,.65,1.}){
                double p=step/100.;auto right=ParsWind::strokes(p,strength,1,style),left=ParsWind::strokes(p,strength,-1,style);
                for(int k=0;k<5;k++){
                    auto r=right[k],l=left[k];assert(r.x>=0&&r.x+r.w<=1.00001);assert(l.x>=0&&l.x+l.w<=1.00001);assert(r.y>=0&&r.y+r.h<=1.00001);assert(r.opacity>=0&&r.opacity<=strength);assert(std::abs(l.x+r.x+r.w-1)<1e-8);assert(std::abs(l.opacity-r.opacity)<1e-8);
                    for(auto s:{r,l}){assert(a.x+s.x*a.w>=lx&&a.x+(s.x+s.w)*a.w<=rx+1e-8);assert(a.y+s.y*a.h>=ty&&a.y+(s.y+s.h)*a.h<=by+1e-8);}
                    samples++;
                }
            }
        }
    }
    auto a=ParsWind::area(0,0,1920,1080),b=ParsWind::area(0,0,1920,1080,99);assert(a.x==b.x&&a.y==b.y&&a.w==b.w&&a.h==b.h);
    assert(a.x+a.w/2==960&&a.y+a.h/2==900);
    assert(ParsWind::direction(0,0)==0&&ParsWind::direction(.014,0)==0&&ParsWind::direction(.3,.4)==0);
    assert(ParsWind::direction(.2,.1)==-1&&ParsWind::direction(-.2,-.1)==1);
    assert(ParsWind::direction(std::numeric_limits<double>::quiet_NaN(),0)==0);
    std::cout<<areas<<" wind area samples; "<<samples<<" wind stroke samples (both directions) passed\n";
}
