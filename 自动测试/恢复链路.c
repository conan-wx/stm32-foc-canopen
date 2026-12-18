#include "recovery.h"
#include <stdio.h>
#include <string.h>
enum { DROP_R=1, DROP_S=2, DROP_T=4 };
typedef struct { const char *name; unsigned mask; int authorize,new_command; } Case;
static const Case cases[]={
    {"baseline",0,0,0}, {"drop_rpdo",DROP_R,1,1},{"drop_sync",DROP_S,1,1},
    {"drop_tpdo",DROP_T,1,1},{"drop_all",7,1,1},
    {"no_permission",DROP_R,0,1},{"no_new_command",DROP_R,1,0}
};
static void run(Case c) {
    Node n; RecoveryMaster m; Frame ans;
    node_init(&n,1,1); master_init(&m,1);
    node_rx(&n,&(Frame){0,2,{1,1}},0,&ans);
    for(uint32_t t=0;t<=800;t++) {
        int auth=-1,cmd=-1,drop=(t>=300 && t<550)?(int)c.mask:0;
        int ctl=-1,delivered=0,sync=0,report=0,fault_before=n.fault;
        if(t%10==0) {
            if(t==20 || (t==620 && c.authorize)) auth=master_authorize(&m,t);
            if(t==60 || (t==700 && c.new_command)) cmd=master_command(&m,t==60?600:-240,t);
            Frame pdo=master_cycle(&m,t);
            ctl=pdo.data[0]+256*pdo.data[1];
            if(!(drop&DROP_R)) { node_rx(&n,&pdo,t,&ans);delivered=1; }
            if(!(drop&DROP_S)) {
                sync=1;
                if(node_rx(&n,&(Frame){0x80,0,{0}},t,&ans) && !(drop&DROP_T)) {
                    master_report(&m,&ans,t); report=1;
                }
            }
        }
        node_tick(&n,t,&ans);
        if(t%10==0 || n.fault!=fault_before)
            printf("%s,%u,%s,%04x,%04x,%d,%d,%d,%d,%d,%d,%d\n",c.name,(unsigned)t,
              master_stage_name(m.stage),n.state,n.fault,(int)n.target,auth,cmd,ctl,delivered,sync,report);
    }
}
int main(void){
    puts("case,ms,master_stage,node_status_hex,node_fault_hex,target_rpm,authorize_accepted,command_accepted,tx_controlword,rpdo_received,sync_received,tpdo_received");
    for(unsigned i=0;i<sizeof(cases)/sizeof(*cases);i++) run(cases[i]);
    return ferror(stdout)?1:0;
}
