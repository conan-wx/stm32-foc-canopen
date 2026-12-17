#ifndef BENCH_SERVO_H
#define BENCH_SERVO_H
#include <stdint.h>
#define FOC_PI 3.14159265358979323846
#define FOC_DT 0.00005
#define FOC_PP 4
#define FOC_R 0.45
#define FOC_L 0.0008
#define FOC_FLUX 0.012
#define FOC_J 0.0002
#define FOC_B 0.0001
#define FOC_BUS 12.0
#define FOC_IMAX 3.0
typedef struct {double sd,sq,sw,iq_ref,id,iq,vd,vq,da,db,dc; unsigned div;} Foc;
void foc_step_tuned(Foc*,int enable,double rpm_ref,double rpm,double el,double ia,double ib,double kp,double ki);
void foc_step(Foc*,int enable,double rpm_ref,double rpm,double el,double ia,double ib);
typedef struct {uint16_t id;uint8_t len,data[8];} Frame;
typedef struct {uint16_t state,cw,heartbeat,fault;uint8_t nmt,id;int8_t mode;int32_t target,rpm;uint32_t last_rpdo,last_hb;int simulated,pending;uint16_t held_cw;int32_t held_target;} Node;
enum {ST_DISABLED=0x40,ST_READY=0x21,ST_ON=0x23,ST_ENABLED=0x27,ST_QUICK=0x07,ST_FAULT=0x08};
void node_init(Node*,unsigned id,int simulated);
int node_rx(Node*,const Frame*,uint32_t now,Frame*);
int node_tick(Node*,uint32_t now,Frame*);
void node_fault(Node*,uint16_t reason);
Frame node_boot(const Node*);
Frame node_tpdo(const Node*);
#endif
