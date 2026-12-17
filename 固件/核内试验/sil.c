#include "sil.h"
#include "../../程序源码/servo.h"
#include <math.h>

SilResult sil_result;
_Static_assert(sizeof(SilRow) == SIL_COLS*4, "Unexpected row layout");
_Static_assert(sizeof(SilResult) == (6+SIL_COLS*SIL_N)*4, "Unexpected capture layout");
typedef struct{double d,q,w,theta;} Motor;

/* Average-value, surface-mounted PMSM. This is a test plant, not hardware input. */
static Motor derivative(Motor p,double alpha,double beta,double load){
 double theta=p.theta*FOC_PP, cs=cos(theta), sn=sin(theta), we=p.w*FOC_PP;
 double vd=alpha*cs+beta*sn,vq=-alpha*sn+beta*cs;
 return (Motor){(vd-FOC_R*p.d+we*FOC_L*p.q)/FOC_L,
  (vq-FOC_R*p.q-we*(FOC_L*p.d+FOC_FLUX))/FOC_L,
  (1.5*FOC_PP*FOC_FLUX*p.q-FOC_B*p.w-load)/FOC_J,p.w};
}
static Motor advance(Motor p,Motor rate,double dt){
 return (Motor){p.d+rate.d*dt,p.q+rate.q*dt,p.w+rate.w*dt,p.theta+rate.theta*dt};
}
static Frame target_frame(unsigned k,int32_t rpm){
 uint16_t cw=k==200?0x06:k==400?0x07:0x0f;
 uint32_t v=(uint32_t)rpm;
 return (Frame){0x201,6,{(uint8_t)cw,0,(uint8_t)(v>>0),(uint8_t)(v>>8),(uint8_t)(v>>16),(uint8_t)(v>>24)}};
}
static int duty_ok(double u){ return u>=-1e-12 && u<=1+1e-12; }
static int32_t scaled(double val,double mul){double v=val*mul;return (int32_t)(v<0?v-.5:v+.5);}

void sil_run(void){
 Node n; Foc c={0}; Motor m={0}; Frame reply;
 node_init(&n,1,1);
 node_rx(&n,&(Frame){0,2,{1,1}},0,&reply);
 for(unsigned k=0;k<=25600;k++){
  double rpm=m.w*(60/(2*FOC_PI)), th=m.theta*FOC_PP, a=cos(th), b=sin(th);
  double ia=a*m.d-b*m.q, ib=-.5*ia+sqrt(3.0)*.5*(b*m.d+a*m.q);
  double load=k>=9000&&k<13200?.04:0;
  unsigned ms=k/20;
  if(k>=200&&k%200==0){
   int32_t ref=k<1000?0:k<14000?300:-220;
   if(k<19000){Frame p=target_frame(k,ref);node_rx(&n,&p,ms,&reply);}
   node_rx(&n,&(Frame){0x080,0,{0}},ms,&reply);
  }
  if(k%20==0)node_tick(&n,ms,&reply);
  if(n.state==ST_FAULT&&!sil_result.fault_us){sil_result.fault_us=k*50;sil_result.reason=n.fault;}
  foc_step_tuned(&c,n.state==ST_ENABLED,n.target,rpm,th,ia,ib,.32,4.5);
  if(!(rpm>=-2000&&rpm<=2000&&fabs(m.d)<=10&&fabs(m.q)<=10&&fabs(c.iq_ref)<=3&&duty_ok(c.da)&&duty_ok(c.db)&&duty_ok(c.dc))){
   sil_result.bad_cycles++;
   break; /* Never convert a non-finite value to an integer. */
  }
  if(k%80==0){
   sil_result.samples[sil_result.count++]=(SilRow){(int32_t)ms,n.target,scaled(rpm,1000),scaled(m.d,1000),scaled(m.q,1000),
    scaled(c.iq_ref,1000),scaled(c.da,1000000),scaled(c.db,1000000),scaled(c.dc,1000000),n.state};
  }
  /* Duties are consumed exclusively by the numerical plant. */
  if(n.state==ST_ENABLED){
   double va=FOC_BUS*(2*c.da-c.db-c.dc)/3,vb=FOC_BUS*(c.db-c.dc)/sqrt(3.0);
   Motor d1=derivative(m,va,vb,load),d2=derivative(advance(m,d1,FOC_DT*.5),va,vb,load);
   m=advance(m,d2,FOC_DT);
  }else{
   m.d=m.q=0;m.w+=FOC_DT*(-FOC_B*m.w-load)/FOC_J;m.theta+=FOC_DT*m.w;
  }
 }
 sil_result.last_rpdo_us=n.last_rpdo*1000;
 sil_result.magic=SIL_MAGIC;
}
