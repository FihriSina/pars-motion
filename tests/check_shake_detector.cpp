#include "../pars_motion/shake_native/shake_detector.h"
#include <cassert>
#include <iostream>
#include <limits>
using ParsShake::Detector;

// Triangle-wave movement, 120 logical px per half swing.
static int wave(Detector &d, int interval, int step, int until=1200) {
    for (int t=0;t<=until;t+=interval) {
        int n=(t/interval*step)%240;
        if(d.update(n<=120?n:240-n,0,std::int64_t(t)*1000)) return t;
    }
    return -1;
}
int main() {
    Detector quick, slow, shortest, hard;
    quick.configure(120,2.5); slow.configure(500,2.5); shortest.configure(50,2.5); hard.configure(120,8);
    int a=wave(quick,5,10), b=wave(slow,5,10), c=wave(shortest,5,10), d=wave(hard,5,10);
    assert(a>=120 && a<=200); assert(b>=500 && b<=650); assert(c>=50 && c<a); assert(d>a);
    std::cout << "Trigger times (fast, default, slow, high threshold): " << c << ", " << a << ", " << b << ", " << d << " ms\n";
    Detector straight, jitter, gentle, pause, reset, invalid, clamped;
    for(int t=0;t<=1200;t+=5) {
        assert(!straight.update(t*2,0,t*1000));
        assert(!jitter.update((t/5)%2?4:0,0,t*1000));
    }
    assert(wave(gentle,50,10)==-1);
    assert(!pause.update(0,0,0)); assert(!pause.update(120,0,60000));
    assert(!pause.update(0,0,500000)); assert(!pause.update(120,0,560000));
    assert(!reset.update(0,0,500000)); assert(!reset.update(120,0,560000));
    assert(!reset.update(0,0,10000));
    assert(!invalid.update(std::numeric_limits<double>::quiet_NaN(),0,0));
    clamped.configure(-100,2.5); assert(wave(clamped,5,10)>=50);
    // No early trigger at very high polling rates; clear removes prior gesture evidence.
    Detector fine; fine.configure(120,2.5); assert(wave(fine,1,2)>=120);
    Detector clear; clear.configure(120,2.5); assert(!clear.update(0,0,0)); assert(!clear.update(120,0,60000)); clear.clear(); assert(!clear.update(0,0,130000));
    std::cout << "Native detector checks passed.\n";
}
