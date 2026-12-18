/* Host model only. Data in Sample beyond wire are a test recorder, not a CANopen mapping. */
#include "slow_gate.h"
#include "plant.h"
#include <stdio.h>

typedef enum { EVEN, ALTERNATE, COMPRESSED, CLUSTER, LONG_GAP, INTERRUPT } Series;
typedef struct { const char *name; GateTiming timing; Series series; int permit,command; } Trial;
static const Trial trials[]={
    {"jitter_pass",GATE_JITTER_8_12,ALTERNATE,1,1},
    {"burst_short",GATE_JITTER_8_12,COMPRESSED,1,1},
    {"burst_equal_span",GATE_JITTER_8_12,CLUSTER,1,1},
    {"over_interval",GATE_JITTER_8_12,LONG_GAP,1,1},
    {"feedback_loss",GATE_JITTER_8_12,INTERRUPT,1,1},
    {"no_permission",GATE_JITTER_8_12,ALTERNATE,0,1},
    {"no_new_command",GATE_JITTER_8_12,ALTERNATE,1,0},
    {"strict_jitter",GATE_STRICT_10,ALTERNATE,1,1},
    {"strict_nominal",GATE_STRICT_10,EVEN,1,1}
};
enum { END_MS=155, SAMPLES=1+END_MS/10 };
typedef struct { Frame wire; int source,arrival,rpm; } Sample;
static int delivery(Series s,int k) {
    static const int short_train[]={10,20,28,36,44,52};
    static const int cluster[]={10,20,32,44,56,60}; /* Same end points, not the same gaps. */
    static const int overflow[]={10,20,29,42,51,60};
    if(s==COMPRESSED || s==CLUSTER || s==LONG_GAP) {
        if(k>5)return -1;
        return (s==COMPRESSED?short_train:s==CLUSTER?cluster:overflow)[k];
    }
    if(s==INTERRUPT && k>=6)return -1;
    if(s==EVEN || k==0)return 10*k+10;
    return 10*k+10-(k%2==0);
}
static void opt(int v) { if(v>=0)printf("%d",v); }
static int run(const Trial *tr) {
    Plant p={.w=20*2*FOC_PI/60}; Foc c={0}; SlowGate g; Node n;
    Frame ack, pending={0}; Sample queue[SAMPLES]={0};
    int last_rx=-1;
    gate_init_timed(&g,1,tr->timing); node_init(&n,1,1);
    node_rx(&n,&(Frame){0,2,{1,1}},0,&ack);
    for(int ms=0;ms<=END_MS;ms++){
        double rpm=p.w*60/(2*FOC_PI);
        if(!isfinite(rpm)||fabs(rpm)>5000)return 1;
        n.rpm=(int32_t)lround(rpm);
        if(ms%10==0) {
            int k=ms/10;
            if(ms)node_rx(&n,&pending,(uint32_t)ms,&ack);
            if(!node_rx(&n,&(Frame){0x80,0,{0}},(uint32_t)ms,&ack))return 1;
            queue[k]=(Sample){ack,ms,delivery(tr->series,k),n.rpm};
        }
        int rx=-1,source=-1,gap=-1,tpdo=0,accepted=-1,permit=-1,request=0,asked=0,result=-1;
        for(int k=0;k<=ms/10;k++) if(queue[k].arrival==ms){
            if(rx>=0)return 1;
            source=queue[k].source;rx=ms;tpdo=queue[k].rpm;
            gap=last_rx>=0?ms-last_rx:-1;
            accepted=gate_report(&g,&queue[k].wire,(uint32_t)ms);
            last_rx=ms;
        }
        if(ms==10 && tr->permit)permit=gate_permit(&g,(uint32_t)ms);
        if(ms==55 || (ms==125 && tr->command)){
            asked=1;request=ms==55?120:-240;
            result=gate_command(&g,request,(uint32_t)ms);
        }
        pending=gate_cycle(&g,(uint32_t)ms);
        node_tick(&n,(uint32_t)ms,&ack);
        printf("%s,%s,%d,",tr->name,tr->timing==GATE_STRICT_10?"strict":"window",ms);
        opt(source);putchar(',');opt(rx);putchar(',');opt(gap);printf(",%.6f,",rpm);
        if(rx>=0)printf("%d",tpdo);
        putchar(',');opt(accepted);
        printf(",%u,%u,%s,%s,",g.count,(unsigned)gate_span(&g),gate_name(g.phase),master_stage_name(g.m.stage));
        opt(permit);putchar(',');if(asked)printf("%d",request);putchar(',');opt(result);
        printf(",%d,%d\n",(int)g.m.demand,(int)n.target);
        for(int u=0;u<20;u++){
            double ang=p.th*FOC_PP,cs=cos(ang),sn=sin(ang);
            double alpha=cs*p.d-sn*p.q,beta=sn*p.d+cs*p.q;
            foc_step_tuned(&c,n.state==ST_ENABLED,n.target,p.w*60/(2*FOC_PI),
                           ang,alpha,-.5*alpha+sqrt(3)*.5*beta,.32,4.5);
            p=plant_advance(p,&c,n.state==ST_ENABLED,0,FOC_J,FOC_B);
        }
    }
    return 0;
}
int main(void) {
    puts("case,policy,ms,source_ms,rx_ms,gap_ms,model_rpm,tpdo_rpm,accepted,low_count,span_ms,gate_state,master_stage,permit,command_rpm,command_result,demand_rpm,node_target_rpm");
    for(unsigned i=0;i<sizeof(trials)/sizeof(*trials);i++)if(run(&trials[i]))return 1;
    return ferror(stdout)?1:0;
}
