// Test the production clock state machine and output the exact preview geometry.
#include "../pars_motion/wind_native/wind_geometry.h"
#include <cassert>
#include <iomanip>
#include <iostream>
#include <limits>
using namespace ParsWind;
static double strongest(const Timeline &t) {
    double out=0.;for(auto s:strokes(t.phase,t.alpha,1,0))out=std::max(out,s.opacity);return out;
}
int main(){
    assert(duration(BurstMs,1.)==1350&&duration(BurstMs,.5)==675&&duration(BurstMs,3.)==2700);
    assert(duration(CancelMs,1.)==220&&duration(CancelMs,3.)==440);
    assert(duration(BurstMs,0.)==0&&duration(BurstMs,-1.)==0&&duration(BurstMs,std::numeric_limits<double>::quiet_NaN())==0);
    // Realistic fast releases and even commits before the first animation frame.
    for(int ms:{0,16,60,120,250,500,850,1000,1200}){
        Timeline t;assert(t.begin(1.));t.tick(double(ms)/BurstMs,.65);
        const auto p=t.phase,a=t.alpha;assert(!t.finish(false,1.));
        assert(t.active&&!t.tracking&&!t.cancelling&&t.phase==p&&t.alpha==a&&t.durationMs==BurstMs);
        if(ms<900){t.tick(900./BurstMs,.65);assert(strongest(t)>.10);}
        if(ms<1200){t.tick(1200./BurstMs,.65);assert(strongest(t)>.03);}
        t.tick(1.,.65);assert(!t.active&&strongest(t)==0.);
    }
    // Even minimum intensity produces a sustained, localized visible window.
    for(double strength:{.15,.65,1.}){
        Timeline t;t.begin(1.);int visible=0;
        for(int ms=0;ms<=BurstMs;++ms){t.tick(double(ms)/BurstMs,strength);if(strongest(t)>=.004)++visible;}
        assert(visible>1100&&visible<BurstMs);
    }
    for(int ms:{50,250,600,1000,1300}){
        Timeline t;t.begin(1.);t.tick(double(ms)/BurstMs,.65);
        const double p=t.phase,a=t.alpha;assert(t.finish(true,1.));assert(!t.tracking&&t.cancelling&&t.active&&t.durationMs<=CancelMs);
        t.tick(0.,1.);assert(t.phase==p&&t.alpha==a);
        double previous=t.alpha;
        for(int i=1;i<=100;++i){t.tick(i/100.,1.);assert(t.alpha<=previous+1e-12&&t.phase>=p);previous=t.alpha;}
        assert(!t.active&&strongest(t)==0.);
    }
    Timeline t;t.begin(1.);assert(!t.finish(true,1.)&&!t.active); // cancelled before a frame
    t.begin(1.);t.tick(.2,.65);t.finish(false,1.);assert(!t.begin(1.,true)&&t.tracking&&t.phase==.2);
    t.tick(.6,.65);t.finish(false,1.);assert(t.begin(1.,true)&&t.phase==0.); // fresh late burst
    t.tick(.3,.65);assert(t.begin(1.,false)&&t.phase==0.); // direction reversal, one clock
    t.tick(1.,.65);assert(!t.active&&t.tracking);assert(!t.finish(false,1.)&&!t.tracking);
    t.begin(1.);t.tick(.5,.65);t.clear();assert(!t.active&&!t.tracking&&strongest(t)==0.);
    t.begin(1.);assert(!t.begin(0.)&&!t.active&&!t.tracking);
    std::cout<<BurstMs<<"\n"<<std::setprecision(17);
    for(int style=0;style<ParsWind::StyleCount;++style)for(int dir:{-1,1})for(double strength:{.15,.65,1.})for(int i=0;i<=100;++i){
        for(auto s:strokes(i/100.,strength,dir,style))std::cout<<s.x<<' '<<s.y<<' '<<s.w<<' '<<s.h<<' '<<s.opacity<<'\n';
    }
}
