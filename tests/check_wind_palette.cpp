// Compare production native palette mapping against the Python preview.
#include "../pars_motion/wind_native/wind_geometry.h"
#include <iostream>
#include <cassert>
int main(){
    using namespace ParsWind;
    for(int style=WaveFirst;style<StyleCount;++style){
        for(auto color:{RGB{230,245,255},RGB{0,191,174},RGB{255,0,0},RGB{0,0,0},RGB{255,255,255}}){
            for(int tone=0;tone<6;++tone){
                auto rgb=waveTone(style,tone,color);
                assert(rgb.r>=0&&rgb.r<=255&&rgb.g>=0&&rgb.g<=255&&rgb.b>=0&&rgb.b<=255);
                std::cout<<rgb.r<<' '<<rgb.g<<' '<<rgb.b<<'\n';
            }
        }
        auto first=strokes(.12,.65,1,style)[0],peak=strokes(.4,.65,1,style)[0],last=strokes(.85,.65,1,style)[0];
        assert(peak.h>first.h&&peak.h>last.h&&first.x<peak.x&&peak.x<last.x);
        assert(strokes(0,.65,1,style)[0].opacity==0&&strokes(1,.65,1,style)[0].opacity==0);
    }
}
