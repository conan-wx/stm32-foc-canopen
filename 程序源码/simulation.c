#include "servo.h"
#include "feedback.h"
#include <errno.h>
#include <inttypes.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
typedef struct{double d,q,w,th;} Plant;
static double plant_j=FOC_J,plant_b=FOC_B,load_magnitude=.055,speed_kp=.085,speed_ki=4.5;
static Plant rhs(Plant p,double va,double vb,double load){
 double angle=p.th*FOC_PP,cs=cos(angle),sn=sin(angle),we=p.w*FOC_PP;
 double vd=va*cs+vb*sn,vq=-va*sn+vb*cs;
 return (Plant){(vd-FOC_R*p.d+we*FOC_L*p.q)/FOC_L,(vq-FOC_R*p.q-we*(FOC_L*p.d+FOC_FLUX))/FOC_L,
 (1.5*FOC_PP*FOC_FLUX*p.q-plant_b*p.w-load)/plant_j,p.w};
}
static Plant add(Plant a,Plant d,double h){return (Plant){a.d+d.d*h,a.q+d.q*h,a.w+d.w*h,a.th+d.th*h};}
static void logframe(FILE*f,unsigned tick,const char *dir,const Frame*x){if(!f)return;fprintf(f,"%.5f,%s,%03X,%u,",tick*FOC_DT,dir,x->id,x->len);for(int i=0;i<x->len;i++)fprintf(f,"%02X",x->data[i]);fputc('\n',f);}
static void deliver(Node*n,FILE*f,unsigned tick,Frame x){Frame o;logframe(f,tick,"master",&x);if(node_rx(n,&x,tick/20,&o))logframe(f,tick,"node",&o);}
static int parse_positive(const char*s,double*val,double lo,double hi){char*end;double x=strtod(s,&end);if(!*s||*end||!isfinite(x)||x<lo||x>hi)return 0;*val=x;return 1;}
static int parse_u32(const char*s,uint32_t *value,uint32_t lo,uint32_t hi){
 char *end;
 if(*s<'0'||*s>'9')return 0;
 errno=0;uintmax_t x=strtoumax(s,&end,10);
 if(*end||errno||x<lo||x>hi)return 0;
 *value=(uint32_t)x;return 1;
}
int main(int argc,char **argv){
 int score=argc==7 && !strcmp(argv[1],"--sweep");
 int custom=argc==9 && !strcmp(argv[3],"--case");
 int feedback=argc==9 && !strcmp(argv[3],"--feedback");
 EncoderFault encoder={0};
 if(feedback){
  double offset,jitter;uint32_t da,ds;
  if(!parse_positive(argv[4],&offset,-180,180)||!parse_positive(argv[5],&jitter,0,90)||
     !parse_u32(argv[6],&da,0,FEEDBACK_MAX_DELAY)||!parse_u32(argv[7],&ds,0,FEEDBACK_MAX_DELAY)||
     !parse_u32(argv[8],&encoder.seed,1,UINT32_MAX))return 2;
  encoder.offset_rad=offset*(FOC_PI/180);encoder.jitter_peak_rad=jitter*(FOC_PI/180);
  encoder.angle_delay=da;encoder.speed_delay=ds;speed_kp=.32;speed_ki=4.5;
 }
 if(score||custom){char **p=argv+(score?2:4);if(!parse_positive(p[0],&plant_j,.00005,.0008)||!parse_positive(p[1],&plant_b,0,.002)||!parse_positive(p[2],&load_magnitude,0,.2)||!parse_positive(p[3],&speed_kp,.01,1)||!parse_positive(p[4],&speed_ki,.1,40))return 2;}
 double over[3]={0},outside[4]={0},worst[4]={0};unsigned saturated=0;

 if(!score && !custom && !feedback && argc!=3 && argc!=4){fprintf(stderr,"用法：%s 轨迹.csv 总线.csv [timeout | --case J B load Kp Ki | --feedback 零偏_电角度 噪声峰值_电角度 角度延迟步数 转速延迟步数 种子]\n",argv[0]);return 2;}
 int timeout=argc==4&&!strcmp(argv[3],"timeout");if(argc==4&&!timeout)return 2;
 FILE *s=score?NULL:fopen(argv[1],"w"),*bus=score?NULL:fopen(argv[2],"w");if(!score&&(!s||!bus)){perror("输出");return 2;}
 if(!score)fputs("time_s,target_rpm,speed_rpm,theta_m_rad,theta_e_rad,id_A,iq_A,iq_ref_A,ia_A,ib_A,ic_A,load_Nm,vd_V,vq_V,duty_a,duty_b,duty_c,statusword,nmt",s);
 if(feedback)fputs(",theta_e_error_deg,rpm_feedback",s);
 if(!score)fputc('\n',s);
 if(!score)fputs("time_s,sender,cob_id_hex,dlc,data_hex\n",bus);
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
  double load=(k>=30000 && k<42000)?load_magnitude:0;
  double rpm=p.w*(60/(2*FOC_PI));
  EncoderSample readback=feedback?observe(&encoder,k,we,rpm):(EncoderSample){we,rpm};
  foc_step_tuned(&c,n.state==ST_ENABLED,n.target,readback.rpm,readback.angle_rad,ia,ib,speed_kp,speed_ki);
  if(feedback && !(isfinite(p.th)&&fabs(rpm)<10000&&fabs(p.d)<35&&fabs(p.q)<35&&
      c.da>=-1e-12&&c.da<=1+1e-12&&c.db>=-1e-12&&c.db<=1+1e-12&&c.dc>=-1e-12&&c.dc<=1+1e-12)){
   fprintf(stderr,"仿真超出积分范围，时间 %.5f s\n",t);fclose(s);fclose(bus);return 3;
  }
  if(score && k>=4000){
   int stage=k<30000?0:k<42000?3:k<51000?-1:k<80000?1:2;
   if(stage>=0){
    const double t0[]={.2,2.55,4,1.5}, delta[]={600,1050,450,600},sgn[]={1,-1,1,0},ref[]={600,-450,0,600};
    double err=rpm-ref[stage]; if(stage<3)over[stage]=fmax(over[stage],100*err*sgn[stage]/delta[stage]);
    if(fabs(err)>fmax(5,.01*delta[stage]))outside[stage]=t-t0[stage]+FOC_DT;
    worst[stage]=fmax(worst[stage],fabs(err));
   }
   if(fabs(c.iq_ref)>2.99999)++saturated;
  }
  if(!score && k%10==0){
   double e=fmod(we,2*FOC_PI);if(e<0)e+=2*FOC_PI;
   fprintf(s,"%.4f,%d,%.6f,%.7f,%.7f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.4f,%.6f,%.6f,%.6f,%.6f,%.6f,%u,%u",t,(int)n.target,rpm,p.th,e,p.d,p.q,c.iq_ref,ia,ib,ic,load,c.vd,c.vq,c.da,c.db,c.dc,n.state,n.nmt);
   if(feedback)fprintf(s,",%.6f,%.6f",(readback.angle_rad-we)*(180/FOC_PI),readback.rpm);
   fputc('\n',s);
  }
  /* Reconstruct the ideal averaged phase voltage from all three bridge duties. */
  double va=FOC_BUS*(2*c.da-c.db-c.dc)/3,vb=FOC_BUS*(c.db-c.dc)/sqrt(3);
  if(n.state==ST_ENABLED){Plant k1=rhs(p,va,vb,load);Plant k2=rhs(add(p,k1,FOC_DT*.5),va,vb,load);p=add(p,k2,FOC_DT);}
  else { /* Disconnected ideal phases: no braking torque; windage and external load remain. */
   p.d=p.q=0;p.w+=FOC_DT*(-plant_b*p.w-load)/plant_j;p.th+=FOC_DT*p.w;
  }
 }
 if(score){
  printf("%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f\n",over[0],over[1],over[2],outside[0],outside[1],outside[2],outside[3],worst[3],saturated*FOC_DT);
  return 0;
 }
 return (fclose(s)|fclose(bus))?1:0;
}
