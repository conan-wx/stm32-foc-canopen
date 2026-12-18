#include "recovery.h"
enum { MAX_REPORT_AGE_MS = 30 };
const char *master_stage_name(MasterStage s) {
    static const char *const names[] = {"locked","reset","ready","on","enable_zero","await_command","running"};
    return names[s];
}
static void lock(RecoveryMaster *m) { m->stage=LOCKED; m->demand=0; }
static int fresh(const RecoveryMaster *m,uint32_t t) {
    return m->seen && (uint32_t)(t-m->last_report)<=MAX_REPORT_AGE_MS;
}
void master_init(RecoveryMaster *m,uint8_t id) { *m=(RecoveryMaster){.id=id,.stage=LOCKED}; }
int master_authorize(RecoveryMaster *m,uint32_t t) {
    if(m->stage!=LOCKED || !fresh(m,t)) return 0;
    if(m->status==ST_FAULT) m->stage=RESET_FAULT;
    else if(m->status==ST_DISABLED) m->stage=REQUEST_READY;
    else return 0;
    m->demand=0;
    return 1;
}
int master_command(RecoveryMaster *m,int32_t rpm,uint32_t t) {
    if(!fresh(m,t) || (m->stage!=AWAIT_COMMAND && m->stage!=RUNNING)
       || m->status!=ST_ENABLED || rpm < -1200 || rpm > 1200) return 0;
    m->stage=RUNNING; m->demand=rpm; return 1;
}
void master_report(RecoveryMaster *m,const Frame *f,uint32_t t) {
    if(f->id!=0x180u+m->id || f->len!=6) return;
    /* Evaluate the gap before replacing the timestamp, even for a late report. */
    if(m->seen && !fresh(m,t)) lock(m);
    m->seen=1; m->last_report=t; m->status=(uint16_t)(f->data[0]|((uint16_t)f->data[1]<<8));
    switch(m->stage) {
    case LOCKED: break;
    case RESET_FAULT:
        if(m->status==ST_DISABLED) m->stage=REQUEST_READY;
        else if(m->status!=ST_FAULT) lock(m);
        break;
    case REQUEST_READY:
        if(m->status==ST_READY) m->stage=REQUEST_ON;
        else if(m->status!=ST_DISABLED) lock(m);
        break;
    case REQUEST_ON:
        if(m->status==ST_ON) m->stage=ENABLE_ZERO;
        else if(m->status!=ST_READY) lock(m);
        break;
    case ENABLE_ZERO:
        if(m->status==ST_ENABLED) m->stage=AWAIT_COMMAND;
        else if(m->status!=ST_ON) lock(m);
        break;
    case AWAIT_COMMAND: case RUNNING:
        if(m->status!=ST_ENABLED) lock(m);
        break;
    }
}
Frame master_cycle(RecoveryMaster *m,uint32_t t) {
    if(!fresh(m,t)) lock(m);
    static const uint16_t words[] = {0,0x0080,6,7,15,15,15};
    uint16_t w=words[m->stage]; uint32_t v=m->stage==RUNNING?(uint32_t)m->demand:0;
    return (Frame){(uint16_t)(0x200u+m->id),6,{(uint8_t)w,(uint8_t)(w>>8),
        (uint8_t)v,(uint8_t)(v>>8),(uint8_t)(v>>16),(uint8_t)(v>>24)}};
}
