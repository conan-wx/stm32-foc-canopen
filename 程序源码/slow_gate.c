#include "slow_gate.h"

static void revoke(SlowGate *g) {
    g->phase=G_IDLE; g->count=0; g->m.stage=LOCKED; g->m.demand=0;
}
static int fresh(const SlowGate *g,uint32_t t) {
    return g->m.seen && (uint32_t)(t-g->m.last_report)<=SLOW_MAX_AGE_MS;
}
const char *gate_name(GateState s) {
    static const char *const a[]={"idle","observing","handshake","released"};
    return a[s];
}
void gate_init(SlowGate *g,uint8_t id) {
    gate_init_timed(g,id,GATE_STRICT_10);
}
void gate_init_timed(SlowGate *g,uint8_t id,GateTiming timing) {
    *g=(SlowGate){.timing=timing==GATE_JITTER_8_12 ? timing : GATE_STRICT_10};
    master_init(&g->m,id);
}
static unsigned upper(const SlowGate *g) {
    return g->timing==GATE_JITTER_8_12 ? GATE_JITTER_MAX_MS : SLOW_PERIOD_MS;
}
static int spacing(const SlowGate *g,uint32_t dt) {
    unsigned lo=g->timing==GATE_JITTER_8_12 ? GATE_JITTER_MIN_MS : SLOW_PERIOD_MS;
    return dt>=lo && dt<=upper(g);
}
uint32_t gate_span(const SlowGate *g) {
    return g->count ? g->receipt[g->count-1]-g->receipt[0] : 0;
}
static void record_low(SlowGate *g,uint32_t t) {
    if(g->count==SLOW_COUNT) {
        for(unsigned i=1;i<SLOW_COUNT;i++) g->receipt[i-1]=g->receipt[i];
        --g->count;
    }
    g->receipt[g->count++]=t;
}
int gate_permit(SlowGate *g,uint32_t t) {
    if(!fresh(g,t)) { revoke(g); return 0; }
    if(g->phase!=G_IDLE || g->m.stage!=LOCKED ||
       (g->m.status!=ST_FAULT && g->m.status!=ST_DISABLED)) return 0;
    g->phase=G_OBSERVING; g->count=0; return 1;
}
static int read_low(const Frame *f) {
    uint32_t u=(uint32_t)f->data[2]|(uint32_t)f->data[3]<<8|
               (uint32_t)f->data[4]<<16|(uint32_t)f->data[5]<<24;
    /* Signed two's-complement without implementation-defined unsigned-to-signed conversion. */
    int64_t v=u<=INT32_MAX?(int64_t)u:(int64_t)u-INT64_C(4294967296);
    return v>=-SLOW_RPM && v<=SLOW_RPM;
}
int gate_report(SlowGate *g,const Frame *f,uint32_t t) {
    if(f->id!=0x180u+g->m.id || f->len!=6) return 0;
    uint32_t gap=t-g->m.last_report;
    if(g->m.seen && (gap==0 || gap>=UINT32_C(0x80000000))) return 0;
    if(g->m.seen && gap>SLOW_MAX_AGE_MS) revoke(g);
    int low=read_low(f);
    if(g->phase==G_HANDSHAKE && (!spacing(g,gap) || !low)) revoke(g);
    master_report(&g->m,f,t);
    if(g->phase==G_OBSERVING) {
        if(g->m.status!=ST_DISABLED && g->m.status!=ST_FAULT) {revoke(g);return 1;}
        if(!low) g->count=0;
        else {
            if(!spacing(g,gap)) g->count=0;
            record_low(g,t);
        }
        if(g->count==SLOW_COUNT && gate_span(g)>=GATE_MIN_SPAN_MS) {
            if(master_authorize(&g->m,t)) g->phase=G_HANDSHAKE;
            else revoke(g);
        }
    } else if(g->phase==G_HANDSHAKE && g->m.stage==AWAIT_COMMAND) {
        g->phase=G_RELEASED;
    } else if((g->phase==G_HANDSHAKE || g->phase==G_RELEASED) && g->m.stage==LOCKED) {
        revoke(g);
    }
    return 1;
}
Frame gate_cycle(SlowGate *g,uint32_t t) {
    if(!fresh(g,t) || (g->phase==G_HANDSHAKE && t-g->m.last_report>upper(g)))
        revoke(g);
    return master_cycle(&g->m,t);
}
int gate_command(SlowGate *g,int32_t rpm,uint32_t t) {
    if(!fresh(g,t)) {revoke(g);return 0;}
    return g->phase==G_RELEASED && master_command(&g->m,rpm,t);
}
