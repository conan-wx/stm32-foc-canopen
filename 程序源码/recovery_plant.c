#include "slow_gate.h"
#include "plant.h"
#include <stdio.h>
#include <string.h>
typedef struct { const char *name; int gated,permit,early_cmd,late_cmd,drive,drop_tpdo; } Trial;
static const Trial cases[]={
    {"v5_baseline",0,1,1,1,0,0},{"gated",1,1,1,1,0,0},
    {"no_new_command",1,1,1,0,0,0},{"external_drive",1,1,1,1,1,0},
    {"missing_feedback",1,1,1,1,0,1},{"no_permission",1,0,1,1,0,0}
};
static int run(const Trial *a) {
    Plant p={0}; Foc c={0}; Node n; SlowGate g; Frame ack;
    node_init(&n,1,1); gate_init(&g,1);
    node_rx(&n,&(Frame){0,2,{1,1}},0,&ack);
    for(unsigned tick=0;tick<=180000;++tick) {
        unsigned ms=tick/20;
        int auth=-1,attempt=-1,request=0,received=0;
        unsigned old_fault=n.fault;
        double rpm=p.w*60/(2*FOC_PI);
        if(!isfinite(rpm) || fabs(rpm)>5000 || !isfinite(p.d) || !isfinite(p.q)) return 1;
        n.rpm=(int32_t)lround(rpm);
        double load=(a->drive && ms>=1700)?-FOC_B*600*(2*FOC_PI)/60:0;
        if(tick%200==0) {
            if(ms==100 || (ms==1900 && a->permit))
                auth=a->gated?gate_permit(&g,ms):master_authorize(&g.m,ms);
            if(ms==300 || (ms==2000 && a->early_cmd) || (ms==8500 && a->late_cmd)) {
                request=ms==300?600:-240;
                attempt=a->gated?gate_command(&g,request,ms):master_command(&g.m,request,ms);
            }
            Frame out=a->gated?gate_cycle(&g,ms):master_cycle(&g.m,ms);
            if(ms<1600 || ms>=1850) {
                node_rx(&n,&out,ms,&ack);
                if(node_rx(&n,&(Frame){0x80,0,{0}},ms,&ack) &&
                   !(a->drop_tpdo && ms>=3500 && ms<3560)){
                    if(a->gated) received=gate_report(&g,&ack,ms);
                    else { master_report(&g.m,&ack,ms); received=1; }
                }
            }
        }
        if(tick%20==0)node_tick(&n,ms,&ack);
        if(tick%200==0 || old_fault!=n.fault) {
            printf("%s,%u,%s,%u,%s,%04x,%04x,%d,%.6f,",a->name,ms,
                a->gated?gate_name(g.phase):"off",g.count,master_stage_name(g.m.stage),
                n.state,n.fault,(int)n.target,rpm);
            if(received)printf("%d",(int)n.rpm);
            printf(",%d,%d,%d,",received,auth,attempt);
            if(attempt!=-1)printf("%d",request);
            printf(",%.8f\n",load);
        }
        double ang=p.th*FOC_PP,cs=cos(ang),sn=sin(ang);
        double alpha=cs*p.d-sn*p.q,beta=sn*p.d+cs*p.q;
        foc_step_tuned(&c,n.state==ST_ENABLED,n.target,rpm,ang,alpha,
                       -.5*alpha+sqrt(3)*.5*beta,.32,4.5);
        p=plant_advance(p,&c,n.state==ST_ENABLED,load,FOC_J,FOC_B);
    }
    return 0;
}
int main(void){
    puts("case,ms,gate_state,low_count,master_stage,node_status_hex,node_fault_hex,target_rpm,shaft_rpm,tpdo_rpm,tpdo_received,authorize_result,command_result,request_rpm,load_Nm");
    for(unsigned i=0;i<sizeof(cases)/sizeof(*cases);++i) if(run(&cases[i]))return 1;
    return ferror(stdout)?1:0;
}
