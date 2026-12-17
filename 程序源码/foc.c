#include "servo.h"
#include <math.h>
static double limit(double x,double m){return fmin(m,fmax(-m,x));}
void foc_step_tuned(Foc *c,int enable,double ref,double speed,double th,double ia,double ib,double kp,double ki){
 if(!enable){*c=(Foc){0};c->da=c->db=c->dc=0.5;return;}
 const double a=ia,b=(ia+2.0*ib)/sqrt(3.0),cs=cos(th),sn=sin(th);
 c->id=cs*a+sn*b;c->iq=-sn*a+cs*b;
 /* Speed loop: 1 kHz; inner current loop: 20 kHz. Anti-windup via tracking. */
 if(c->div++%20==0){
   double e=(ref-speed)*(2*FOC_PI/60), u=kp*e+c->sw;
   c->iq_ref=limit(u,FOC_IMAX);
   c->sw+=.001*(ki*e+100.0*(c->iq_ref-u));c->sw=limit(c->sw,FOC_IMAX);
 }
 double ed=-c->id,eq=c->iq_ref-c->iq,we=speed*(2*FOC_PI/60)*FOC_PP;
 double vd=1.35*ed+c->sd-we*FOC_L*c->iq;
 double vq=1.35*eq+c->sq+we*(FOC_L*c->id+FOC_FLUX);
 double vmax=FOC_BUS/sqrt(3.0),vlen=hypot(vd,vq),scale=vlen>vmax?vmax/vlen:1;
 c->vd=vd*scale;c->vq=vq*scale;
 c->sd+=FOC_DT*(650*ed+900*(c->vd-vd));c->sq+=FOC_DT*(650*eq+900*(c->vq-vq));
 double va=cs*c->vd-sn*c->vq, vb0=sn*c->vd+cs*c->vq;
 double vb=-.5*va+.5*sqrt(3.0)*vb0,vc=-va-vb;
 double offset=-.5*(fmax(va,fmax(vb,vc))+fmin(va,fmin(vb,vc)));
 c->da=.5+(va+offset)/FOC_BUS;c->db=.5+(vb+offset)/FOC_BUS;c->dc=.5+(vc+offset)/FOC_BUS;
}

void foc_step(Foc*c,int en,double ref,double rpm,double th,double ia,double ib){foc_step_tuned(c,en,ref,rpm,th,ia,ib,.085,4.5);}
