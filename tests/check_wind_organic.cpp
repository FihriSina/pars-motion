#include "../pars_motion/wind_native/wind_organic.h"
#include <cassert>
#include <iomanip>
#include <iostream>
using namespace ParsWind;
int main(){
    assert(organicFrame(0)==0 && organicFrame(1)==OrganicSteps);
    assert(organicFrame(-.1)==0 && organicFrame(1.1)==OrganicSteps);
    std::cout<<OrganicSteps<<'\n'<<std::setprecision(17);
    for(int style=0;style<12;++style)for(int frame=-1;frame<=OrganicSteps;++frame){
        for(int y=0;y<=64;y+=8)for(int x=0;x<=192;x+=16){
            auto p=organicPoint(style,frame,x,y);
            assert(p.x>=0&&p.x<=192&&p.y>=0&&p.y<=64);
            if(frame<0)assert(p.x==x&&p.y==y);
            if(y==64)assert(p.y==64);
            std::cout<<p.x<<' '<<p.y<<'\n';
        }
    }
}
