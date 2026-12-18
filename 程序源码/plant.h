#ifndef AVERAGED_HOST_PLANT_H
#define AVERAGED_HOST_PLANT_H
#include "servo.h"
#include <math.h>
typedef struct{double d,q,w,th;} Plant;
static inline Plant plant_rhs(Plant p,double va,double vb,double load,double plant_j,double plant_b){
 double angle=p.th*FOC_PP,cs=cos(angle),sn=sin(angle),we=p.w*FOC_PP;
 double vd=va*cs+vb*sn,vq=-va*sn+vb*cs;
 return (Plant){(vd-FOC_R*p.d+we*FOC_L*p.q)/FOC_L,(vq-FOC_R*p.q-we*(FOC_L*p.d+FOC_FLUX))/FOC_L,
 (1.5*FOC_PP*FOC_FLUX*p.q-plant_b*p.w-load)/plant_j,p.w};
}
static inline Plant plant_add(Plant a,Plant d,double h){return (Plant){a.d+d.d*h,a.q+d.q*h,a.w+d.w*h,a.th+d.th*h};}
static inline Plant plant_advance(Plant p,const Foc *c,int enabled,double load,double plant_j,double plant_b){
  /* Reconstruct the ideal averaged phase voltage from all three bridge duties. */
  double va=FOC_BUS*(2*c->da-c->db-c->dc)/3,vb=FOC_BUS*(c->db-c->dc)/sqrt(3);
  if(enabled){Plant k1=plant_rhs(p,va,vb,load,plant_j,plant_b);Plant k2=plant_rhs(plant_add(p,k1,FOC_DT*.5),va,vb,load,plant_j,plant_b);p=plant_add(p,k2,FOC_DT);}
  else { /* Disconnected ideal phases: no braking torque; windage and external load remain. */
   p.d=p.q=0;p.w+=FOC_DT*(-plant_b*p.w-load)/plant_j;p.th+=FOC_DT*p.w;
  }
 return p;
}
#endif
