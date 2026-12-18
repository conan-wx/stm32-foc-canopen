#include "recovery.h"
#include <stdio.h>
/* Keep checks enabled even if the caller compiles with NDEBUG. */
#define CHECK(x) do { if(!(x)) { fprintf(stderr,"line %d: %s\n",__LINE__,#x);return 1; } } while(0)
static Frame report(uint16_t w) { return (Frame){0x183,6,{(uint8_t)w,(uint8_t)(w>>8),0x58,2,0,0}}; }
static void send(RecoveryMaster *m,uint16_t w,uint32_t t) {
    Frame f=report(w);master_report(m,&f,t);
}
static int stopped(Frame f) {
    if(f.id!=0x203 || f.len!=6) return 0;
    for(size_t i=0;i<6;i++) if(f.data[i]) return 0;
    return 1;
}
int main(void) {
    RecoveryMaster m; const uint32_t start=UINT32_MAX-10; master_init(&m,3);
    CHECK(!master_authorize(&m,start)); CHECK(stopped(master_cycle(&m,start)));
    Frame wrong=report(ST_DISABLED);wrong.id=0x182;master_report(&m,&wrong,start);
    wrong.id=0x183;wrong.len=5;master_report(&m,&wrong,start);
    CHECK(!m.seen && !master_authorize(&m,start));
    send(&m,ST_DISABLED,start);
    CHECK(master_authorize(&m,start)); CHECK(!master_command(&m,50,start));
    CHECK(master_cycle(&m,start).data[0]==6);
    /* Wrong successor: no skipped state is treated as permission to run. */
    send(&m,ST_ENABLED,start);CHECK(stopped(master_cycle(&m,start)));CHECK(!master_authorize(&m,start));
    send(&m,ST_FAULT,start);CHECK(master_authorize(&m,start));
    CHECK(master_cycle(&m,start).data[0]==128);send(&m,ST_DISABLED,start+1);
    CHECK(master_cycle(&m,start+1).data[0]==6);send(&m,ST_READY,start+2);
    CHECK(master_cycle(&m,start+2).data[0]==7);send(&m,ST_ON,start+3);
    Frame zero=master_cycle(&m,start+3);CHECK(zero.data[0]==15 && zero.data[2]==0);
    send(&m,ST_ENABLED,start+4);CHECK(!master_command(&m,-1201,start+4)); CHECK(!master_command(&m,1201,start+4));
    CHECK(master_command(&m,-240,start+4));Frame rev=master_cycle(&m,start+34);
    CHECK(rev.data[0]==15 && rev.data[2]==0x10 && rev.data[3]==0xff && rev.data[4]==0xff && rev.data[5]==0xff);
    CHECK(!master_command(&m,1200,start+35)); CHECK(stopped(master_cycle(&m,start+35)));
    CHECK(!master_authorize(&m,start+35));send(&m,ST_ENABLED,start+35);
    CHECK(!master_command(&m,600,start+35));CHECK(!master_authorize(&m,start+35));
    send(&m,ST_DISABLED,44);CHECK(master_authorize(&m,44));
    send(&m,ST_READY,75); /* 31 ms gap observed in receive path before cycle() */
    CHECK(m.stage==LOCKED && stopped(master_cycle(&m,75)));
    puts("通过：反馈时龄 30/31 ms、计数器跨零、节点号和帧长、状态跳级、授权和速度范围。");
    return 0;
}
