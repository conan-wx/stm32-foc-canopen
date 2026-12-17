#include "servo.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
static int ntest;
#define T(x) do { assert(x);ntest++; } while(0)
static Frame call(Node*n,int cmd,int idx,int sub,uint32_t v){
 Frame f={0x601,8,{cmd,(uint8_t)idx,(uint8_t)(idx>>8),sub,(uint8_t)v,(uint8_t)(v>>8),(uint8_t)(v>>16),(uint8_t)(v>>24)}},o={0};
 node_rx(n,&f,20,&o);return o;
}
static unsigned val(Frame f){return (unsigned)f.data[4]|(unsigned)f.data[5]<<8|(unsigned)f.data[6]<<16|(unsigned)f.data[7]<<24;}
static Frame pdo(Node*n,uint16_t w,int32_t v,uint32_t t,int sync){
 Frame p={0x201,6,{(uint8_t)w,0,(uint8_t)v,(uint8_t)((uint32_t)v>>8),(uint8_t)((uint32_t)v>>16),(uint8_t)((uint32_t)v>>24)}},o={0};
 node_rx(n,&p,t,&o);
 if(sync)node_rx(n,&(Frame){0x80,0,{0}},t,&o);
 return o;
}
static void start(Node*n){Frame o;node_rx(n,&(Frame){0,2,{1,1}},5,&o);}
int main(void){
 Node n;Frame h;node_init(&n,1,1);T(n.nmt==127&&n.state==ST_DISABLED);
 T(node_boot(&n).id==0x701&&node_boot(&n).data[0]==0);
 T(!node_tick(&n,99,&h));T(node_tick(&n,100,&h)&&h.data[0]==127);
 T(call(&n,0x40,0x6041,0,0).data[0]==0x4b);T(val(call(&n,0x40,0x6061,0,0))==9);
 T(val(call(&n,0x2b,0x6041,0,0))==0x06010002);T(val(call(&n,0x40,0xadde,0,0))==0x06020000);
 T(val(call(&n,0x23,0x1017,0,22))==0x06070010);T(val(call(&n,0x2b,0x1017,1,22))==0x06090011);
 T(val(call(&n,0x2b,0x1017,0,1))==0x06090030);T(call(&n,0x2b,0x1017,0,250).data[0]==0x60);
 T(val(call(&n,0x2f,0x6060,0,1))==0x06090030);T(val(call(&n,0x23,0x60ff,0,0))==0x08000022);
 pdo(&n,15,100,0,1);T(n.state==ST_DISABLED);start(&n);T(n.nmt==5);
 pdo(&n,15,100,10,1);T(n.state==ST_DISABLED);pdo(&n,6,100,20,0);T(n.state==ST_DISABLED);
 node_rx(&n,&(Frame){0x80,0,{0}},20,&h);T(n.state==ST_READY);pdo(&n,7,100,30,1);T(n.state==ST_ON);
 h=pdo(&n,15,-600,40,1);T(n.state==ST_ENABLED&&n.target==-600&&h.id==0x181&&h.len==6&&h.data[0]==ST_ENABLED);
 pdo(&n,15,0,50,0);T(n.target==-600);node_rx(&n,&(Frame){0x80,0,{0}},50,&h);T(n.target==0);
 T(val(call(&n,0x23,0x60ff,0,1201))==0x06090030);node_tick(&n,150,&h);T(n.state==ST_ENABLED);node_tick(&n,151,&h);
 T(n.state==ST_FAULT&&n.fault==0x8130&&n.target==0);
 pdo(&n,15,100,160,1);T(n.state==ST_FAULT);
 pdo(&n,128,0,170,1);T(n.state==ST_DISABLED&&n.fault==0);
 pdo(&n,6,0,180,1);pdo(&n,7,0,190,1);pdo(&n,15,0,200,1);pdo(&n,15,1400,210,1);T(n.state==ST_FAULT&&n.fault==0xff02);
 node_init(&n,1,0);start(&n);pdo(&n,6,0,1,1);pdo(&n,7,0,2,1);pdo(&n,15,100,3,1);T(n.state!=ST_ENABLED&&n.target==0);
 node_rx(&n,&(Frame){0,2,{2,1}},5,&h);T(n.nmt==4&&!call(&n,0x40,0x6041,0,0).len);
 Foc c={0};foc_step(&c,0,0,0,0,1,1);T(c.iq_ref==0&&c.da==.5&&c.db==.5&&c.dc==.5);
 for(int i=0;i<24000;i++){foc_step(&c,1,1200,0,i*.005,.4,-.2);assert(c.da>=-1e-12&&c.da<=1+1e-12&&c.db>=-1e-12&&c.db<=1+1e-12&&c.dc>=-1e-12&&c.dc<=1+1e-12);assert(hypot(c.vd,c.vq)<=FOC_BUS/sqrt(3.0)+1e-9);}
 T(fabs(c.iq_ref)<=3.0&&fabs(c.sw)<=3.0);
 printf("%d 项协议与控制断言通过；另检查 24000 个调制周期。\n",ntest);return 0;
}
