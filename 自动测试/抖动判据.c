#include "slow_gate.h"
#include <stdio.h>
#define CHECK(x) do{if(!(x)){fprintf(stderr,"%d: %s\n",__LINE__,#x);return 1;}}while(0)

static Frame report(uint16_t st,int32_t rpm) {
    uint32_t x=(uint32_t)rpm;
    return (Frame){0x181,6,{(uint8_t)st,(uint8_t)(st>>8),(uint8_t)x,
                   (uint8_t)(x>>8),(uint8_t)(x>>16),(uint8_t)(x>>24)}};
}
static int put(SlowGate *g,uint16_t st,int32_t rpm,uint32_t t) {
    Frame f=report(st,rpm);
    return gate_report(g,&f,t);
}
static void start(SlowGate *g,GateTiming p,uint32_t t) {
    gate_init_timed(g,1,p);put(g,ST_DISABLED,0,t);gate_permit(g,t);
}
static uint32_t five(SlowGate *g,GateTiming p,uint32_t t){
    start(g,p,t);
    for(unsigned k=0;k<5;k++){
        t+=p==GATE_STRICT_10 || k==0?10:((k&1)?9:11);
        put(g,ST_DISABLED,k%2?30:-30,t);
    }
    return t;
}
static int enabled_at(SlowGate *g,GateTiming p,uint32_t t,unsigned dt) {
    t=five(g,p,t);
    for(unsigned i=0;i<3;i++){
        const uint16_t states[]={ST_READY,ST_ON,ST_ENABLED};
        for(unsigned j=0;j<dt;j++)(void)gate_cycle(g,t+j);
        t+=dt;
        put(g,states[i],0,t); (void)gate_cycle(g,t);
    }
    return g->phase==G_RELEASED && gate_command(g,60,t);
}
static int exhaustive(GateTiming p){
    const uint32_t base=UINT32_MAX-23;
    for(unsigned n=0;n<2401;n++){
        SlowGate g;unsigned code=n,total=0;int allowed=1;
        uint32_t t=base;
        start(&g,p,t);put(&g,ST_DISABLED,-30,t+=10);
        for(unsigned k=0;k<4;k++){
            unsigned dt=7+code%7;code/=7;total+=dt;
            allowed&=p==GATE_STRICT_10 ? dt==10 : dt>=8 && dt<=12;
            put(&g,ST_DISABLED,30,t+=dt);
        }
        CHECK((g.phase==G_HANDSHAKE)==(allowed && total>=40));
    }
    return 0;
}
int main(void) {
    SlowGate g;const uint32_t base=UINT32_MAX-29;
    for(int pol=GATE_STRICT_10;pol<=GATE_JITTER_8_12;pol++){
        GateTiming p=(GateTiming)pol;
        CHECK(exhaustive(p)==0);
        for(unsigned dt=7;dt<=13;dt++)CHECK(enabled_at(&g,p,base,dt)==
            (p==GATE_JITTER_8_12?(dt>=8 && dt<=12):dt==10));
    }
    start(&g,GATE_JITTER_8_12,base);uint32_t t=base+10;
    for(unsigned k=0;k<5;k++)put(&g,ST_DISABLED,0,t+k*8);
    t+=32;CHECK(g.count==5 && gate_span(&g)==32 && g.phase==G_OBSERVING);
    put(&g,ST_DISABLED,-30,t+=12);CHECK(g.count==5 && gate_span(&g)==36 && g.phase==G_OBSERVING);
    put(&g,ST_DISABLED,30,t+=12);CHECK(g.count==5 && gate_span(&g)==40 && g.phase==G_HANDSHAKE);
    /* A repeated or out-of-order arrival neither advances the gate nor refreshes the watchdog. */
    CHECK(!put(&g,ST_READY,30,t) && !put(&g,ST_READY,30,t-1) && g.m.stage==REQUEST_READY);
    Frame invalid=report(ST_READY,0);invalid.id++;
    CHECK(!gate_report(&g,&invalid,t+10));invalid.id--;invalid.len=5;
    CHECK(!gate_report(&g,&invalid,t+11) && g.m.last_report==t);
    CHECK(gate_cycle(&g,t+12).data[0]==6);CHECK(gate_cycle(&g,t+13).data[0]==0);
    CHECK(g.phase==G_IDLE && !gate_command(&g,60,t+13));
    start(&g,GATE_JITTER_8_12,base);put(&g,ST_DISABLED,0,base+10);
    put(&g,ST_DISABLED,INT32_MIN,base+20);CHECK(g.count==0);
    put(&g,ST_DISABLED,INT32_MAX,base+30);CHECK(g.count==0);
    CHECK(gate_cycle(&g,base+60).data[0]==0 && g.phase==G_OBSERVING);
    CHECK(gate_cycle(&g,base+61).data[0]==0 && g.phase==G_IDLE);
    t=five(&g,GATE_JITTER_8_12,base);
    put(&g,ST_READY,31,t+10); CHECK(g.phase==G_IDLE && !g.count);
    t=five(&g,GATE_JITTER_8_12,base);
    put(&g,ST_READY,0,t+31);CHECK(g.phase==G_IDLE && !g.count);
    /* The post-handshake age bound is 30 ms, not the 12 ms handshake bound. */
    CHECK(enabled_at(&g,GATE_JITTER_8_12,base,11));t=g.m.last_report;
    CHECK(gate_command(&g,-100,t+30));CHECK(!gate_command(&g,-100,t+31) && !g.m.demand);
    puts("通过：两种策略各 2401 组四间隔组合、滚动观察窗、握手全段、接收顺序和跨零超时。");
    return 0;
}
