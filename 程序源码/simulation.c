#include "servo.h"
#include <math.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
typedef struct{double d,q,w,th;} Plant;
static Plant rhs(Plant p,double va,double vb,double load){
 double angle=p.th*FOC_PP,cs=cos(angle),sn=sin(angle),we=p.w*FOC_PP;
 double vd=va*cs+vb*sn,vq=-va*sn+vb*cs;
 return (Plant){(vd-FOC_R*p.d+we*FOC_L*p.q)/FOC_L,(vq-FOC_R*p.q-we*(FOC_L*p.d+FOC_FLUX))/FOC_L,
 (1.5*FOC_PP*FOC_FLUX*p.q-FOC_B*p.w-load)/FOC_J,p.w};
}
static Plant add(Plant a,Plant d,double h){return (Plant){a.d+d.d*h,a.q+d.q*h,a.w+d.w*h,a.th+d.th*h};}
static void logframe(FILE*f,unsigned tick,const char *dir,const Frame*x){fprintf(f,"%.5f,%s,%03X,%u,",tick*FOC_DT,dir,x->id,x->len);for(int i=0;i<x->len;i++)fprintf(f,"%02X",x->data[i]);fputc('\n',f);}
static void deliver(Node*n,FILE*f,unsigned tick,Frame x){Frame o;logframe(f,tick,"master",&x);if(node_rx(n,&x,tick/20,&o))logframe(f,tick,"node",&o);}
int main(int argc,char **argv){
 if(argc!=3 && argc!=4){fprintf(stderr,"用法：%s 轨迹.csv 总线.csv [timeout]\n",argv[0]);return 2;}
 int timeout=argc==4&&!strcmp(argv[3],"timeout");if(argc==4&&!timeout)return 2;
 FILE *s=fopen(argv[1],"w"),*bus=fopen(argv[2],"w");if(!s||!bus){perror("输出");return 2;}
 fputs("time_s,target_rpm,speed_rpm,theta_m_rad,theta_e_rad,id_A,iq_A,iq_ref_A,ia_A,ib_A,ic_A,load_Nm,vd_V,vq_V,duty_a,duty_b,duty_c,statusword,nmt\n",s);
 fputs("time_s,sender,cob_id_hex,dlc,data_hex\n",bus);
 Node n;node_init(&n,1,1);Frame boot=node_boot(&n);logframe(bus,0,"node",&boot);
 Foc c={0};Plant p={0};
 for(unsigned k=0;k<=100000;k++){
  double t=k*FOC_DT;uint32_t ms=k/20;
  if(k==200)deliver(&n,bus,k,(Frame){0,2,{1,1}});
  if(k==400)deliver(&n,bus,k,(Frame){0x601,8,{0x2f,0x60,0x60,0,9}});
  n.rpm=(int32_t)lround(p.w*60/(2*FOC_PI));
  if(k>=600 && k%200==0){
   int32_t target=k<4000?0:k<51000?600:k<80000?-450:0;
   uint16_t cw=k==600?6:k==800?7:15;
   if(!(timeout&&k>=36000))deliver(&n,bus,k,(Frame){0x201,6,{(uint8_t)cw,0,(uint8_t)target,(uint8_t)((uint32_t)target>>8),(uint8_t)((uint32_t)target>>16),(uint8_t)((uint32_t)target>>24)}});
   deliver(&n,bus,k,(Frame){0x080,0,{0}});
  }
  if(k%20==0){Frame h;if(node_tick(&n,ms,&h))logframe(bus,k,"node",&h);}
  double we=p.th*FOC_PP,cs=cos(we),sn=sin(we),a=cs*p.d-sn*p.q,b=sn*p.d+cs*p.q;
  double ia=a,ib=-.5*a+sqrt(3)*.5*b,ic=-ia-ib;
  double load=(k>=30000 && k<42000)?.055:0;
  double rpm=p.w*(60/(2*FOC_PI));
  foc_step(&c,n.state==ST_ENABLED,n.target,rpm,we,ia,ib);
  if(k%10==0){
   double e=fmod(we,2*FOC_PI);if(e<0)e+=2*FOC_PI;
   fprintf(s,"%.4f,%d,%.6f,%.7f,%.7f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.4f,%.6f,%.6f,%.6f,%.6f,%.6f,%u,%u\n",t,(int)n.target,rpm,p.th,e,p.d,p.q,c.iq_ref,ia,ib,ic,load,c.vd,c.vq,c.da,c.db,c.dc,n.state,n.nmt);
  }
  /* Reconstruct the ideal averaged phase voltage from all three bridge duties. */
  double va=FOC_BUS*(2*c.da-c.db-c.dc)/3,vb=FOC_BUS*(c.db-c.dc)/sqrt(3);
  if(n.state==ST_ENABLED){Plant k1=rhs(p,va,vb,load);Plant k2=rhs(add(p,k1,FOC_DT*.5),va,vb,load);p=add(p,k2,FOC_DT);}
  else { /* Disconnected ideal phases: no braking torque; windage and external load remain. */
   p.d=p.q=0;p.w+=FOC_DT*(-FOC_B*p.w-load)/FOC_J;p.th+=FOC_DT*p.w;
  }
 }
 return (fclose(s)|fclose(bus))?1:0;
}
