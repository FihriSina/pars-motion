#include "../pars_motion/wind_native/wind_edges.h"
#include <iostream>
int main(){
    for(int y=0;y<128;++y)for(int x=0;x<384;++x){
        const unsigned char a=static_cast<unsigned char>(ParsWind::waveEdgeAlpha((x+.5)/2.,(y+.5)/2.)*255.+.5);
        std::cout.put(static_cast<char>(a));
    }
}
