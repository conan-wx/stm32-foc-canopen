#include "slow_gate.h"
#include <stdio.h>
#define CHECK(x) do {if(!(x)){fprintf(stderr,"%d: %s\n",__LINE__,#x);return 1;}}while(0)
static Frame rep(unsigned st,int32_t v) {
    uint32_t u=(uint32_t)v;
    return (Frame){0x183,6,{(uint8_t)st,(uint8_t)(st>>8),(uint8_t)u,
        (uint8_t)(u>>8),(uint8_t)(u>>16),(uint8_t)(u>>24)}};
}
static int put(SlowGate *g,unsigned st,int32_t v,uint32_t t) {
    Frame f=rep(st,v);return gate_report(g,&f,t);
}
static void start(SlowGate *g,uint32_t t){
    gate_init(g,3);put(g,ST_DISABLED,0,t);gate_permit(g,t);
}
int main(void) {
    SlowGate g;const uint32_t t=UINT32_MAX-25;
    gate_init(&g,3);CHECK(!gate_permit(&g,t));
    Frame bad=rep(ST_DISABLED,0);bad.id++;
    CHECK(!gate_report(&g,&bad,t));bad.id--;bad.len=5;
    CHECK(!gate_report(&g,&bad,t) && !g.m.seen);
    start(&g,t);
    for(unsigned i=1;i<=4;i++) {
        CHECK(put(&g,ST_DISABLED,i%2?30:-30,t+10*i));
        CHECK(!put(&g,ST_DISABLED,0,t+10*i) && !put(&g,ST_DISABLED,0,t+10*i-1));
        CHECK(g.count==i && !gate_command(&g,-240,t+10*i));
        CHECK(gate_cycle(&g,t+10*i).data[0]==0);
    }
    CHECK(put(&g,ST_DISABLED,-31,t+50) && g.count==0);
    CHECK(put(&g,ST_DISABLED,31,t+60) && g.count==0);
    CHECK(put(&g,ST_DISABLED,0,t+70) && g.count==1);
    CHECK(put(&g,ST_DISABLED,0,t+90) && g.count==1);
    for(unsigned dt=100;dt<=130;dt+=10)put(&g,ST_DISABLED,0,t+dt);
    CHECK(g.phase==G_HANDSHAKE && gate_cycle(&g,t+130).data[0]==6);
    /* An out-of-band speed or a missing report while stepping through enable blocks the next word. */
    put(&g,ST_READY,31,t+140);CHECK(g.phase==G_IDLE && gate_cycle(&g,t+140).data[0]==0);
    start(&g,t);for(unsigned i=1;i<=5;i++) put(&g,ST_DISABLED,0,t+10*i);
    CHECK(gate_cycle(&g,t+61).data[0]==0 && g.phase==G_IDLE);
    start(&g,t);put(&g,ST_DISABLED,INT32_MIN,t+10);CHECK(g.count==0);
    CHECK(gate_cycle(&g,t+40).data[0]==0 && g.phase==G_OBSERVING);
    CHECK(gate_cycle(&g,t+41).data[0]==0 && g.phase==G_IDLE);
    CHECK(put(&g,ST_DISABLED,0,t+42) && g.phase==G_IDLE && !gate_command(&g,-240,t+42));
    start(&g,t);put(&g,ST_DISABLED,0,t+31);CHECK(g.phase==G_IDLE && !g.count);
    start(&g,t);for(unsigned i=1;i<=5;i++)put(&g,ST_DISABLED,-30,t+10*i);
    put(&g,ST_READY,-28,t+60);put(&g,ST_ON,-24,t+70);
    Frame z=gate_cycle(&g,t+70);CHECK(z.data[0]==15 && z.data[2]==0 && z.data[3]==0);
    CHECK(!gate_command(&g,-240,t+70));
    put(&g,ST_ENABLED,-23,t+80);CHECK(g.phase==G_RELEASED);
    CHECK(gate_command(&g,-240,t+80));CHECK(!gate_command(&g,-240,t+111));
    CHECK(g.phase==G_IDLE && gate_cycle(&g,t+111).data[0]==0);
    puts("通过：正负边界、同刻重复、接收顺序、跨零、漏采样、许可失效与零给定握手。");
    return 0;
}
