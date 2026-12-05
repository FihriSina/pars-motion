// Production geometry and state machine, without Qt or compositor doubles.
#include "../pars_motion/capsule_native/capsule_geometry.h"
#include <cassert>
#include <iostream>
using namespace ParsCapsule;
int main(){
    ScrollMotion s;assert(!s.running);s.axis(true);assert(s.running&&s.direction==1.&&s.opacity()>.20);
    s.advance(30);assert(s.opacity()>.70);s.axis(true);s.advance(60);assert(s.opacity()==1.);
    for(int i=0;i<1000;++i){s.axis(i%2==0);s.advance(12);assert(s.running&&s.opacity()==1.&&s.direction>=0.&&s.direction<=1.);}
    s.axis(false);s.advance(DirectionMs);assert(s.direction==0.);s.advance(MagnifiedIdleMs);assert(s.running&&s.opacity()<1.);s.advance(MagnifiedLeaveMs);assert(!s.running&&s.opacity()==0.);
    s.axis(true);s.advance(MagnifiedIdleMs+100);const auto alpha=s.opacity();assert(alpha>0.&&alpha<1.);s.axis(false);assert(s.opacity()==alpha);s.advance(100);assert(s.opacity()==1.);
    s.leave();s.advance(MagnifiedLeaveMs);assert(!s.running);s.axis(true);s.reset();assert(!s.running);
    s.axis(true);s.advance(10000);assert(!s.running);
    int samples=0;for(int size:{0,18,24,32,56,128})for(double scale:{1.,1.2,2.7,3.,6.})for(int phase=0;phase<=100;++phase)for(int dir=0;dir<=100;++dir){
        const double f=logicalScale(size)*scale,y=barY(dir/100.,phase/100.);
        assert(f>0&&f<=56./59.4*6.);assert(y>=16.&&y<=48.);assert(y-BarH/2>=BodyY&&y+BarH/2<=BodyY+BodyH);
        assert(BarX>=BodyX&&BarX+BarW<=BodyX+BodyW);++samples;
    }
    std::cout<<samples<<" magnified capsule geometry samples and scroll state scenarios passed\n";
}
