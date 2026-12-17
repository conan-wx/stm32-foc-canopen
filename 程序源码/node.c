#include "servo.h"
static void put(uint8_t *p,uint32_t x){for(int i=0;i<4;i++)p[i]=(uint8_t)(x>>(8*i));}
static uint16_t get16(const uint8_t *p){return (uint16_t)(p[0]|(uint16_t)p[1]<<8);}
static uint32_t get(const uint8_t *p){return (uint32_t)get16(p)|(uint32_t)get16(p+2)<<16;}
void node_init(Node *n,unsigned id,int simulated){*n=(Node){.state=ST_DISABLED,.heartbeat=100,.mode=9,.nmt=127,.id=(uint8_t)id,.simulated=simulated};}
Frame node_boot(const Node*n){return (Frame){.id=(uint16_t)(0x700+n->id),.len=1,.data={0}};}
Frame node_tpdo(const Node*n){Frame f={.id=(uint16_t)(0x180+n->id),.len=6};f.data[0]=n->state;f.data[1]=n->state>>8;put(&f.data[2],(uint32_t)n->rpm);return f;}
void node_fault(Node*n,uint16_t reason){n->state=ST_FAULT;n->fault=reason;n->target=0;n->pending=0;}
static void cw(Node *n,uint16_t w,uint32_t t){
 int rising=(w&0x80)&&!(n->cw&0x80);n->cw=w;
 if(n->state==ST_FAULT){if(rising){n->fault=0;n->state=ST_DISABLED;}return;}
 if(!(w&2)){n->state=ST_DISABLED;n->target=0;return;}
 if(!(w&4)){if(n->state==ST_ENABLED)n->state=ST_QUICK;n->target=0;return;}
 if((w&0x87)==6){n->state=ST_READY;n->target=0;return;}
 if((w&0x8f)==7 && (n->state==ST_READY||n->state==ST_ENABLED||n->state==ST_ON)){n->state=ST_ON;n->target=0;return;}
 if((w&0x8f)==15 && n->state==ST_ON && n->simulated && n->nmt==5){n->state=ST_ENABLED;n->last_rpdo=t;}
}
static int readod(Node *n,uint16_t idx,uint32_t *v){
 switch(idx){case 0x1000:*v=0x00020192;return 4;case 0x1017:*v=n->heartbeat;return 2;
 case 0x603f:*v=n->fault;return 2;case 0x6040:*v=n->cw;return 2;case 0x6041:*v=n->state;return 2;
 case 0x6060:case 0x6061:*v=n->mode;return 1;case 0x606c:*v=(uint32_t)n->rpm;return 4;
 case 0x60ff:*v=(uint32_t)n->target;return 4;default:return 0;}
}
static uint32_t writeod(Node*n,uint16_t idx,uint32_t v,uint32_t t){
 switch(idx){
 case 0x1017: if(v!=0 && (v<10||v>60000))return 0x06090030;n->heartbeat=(uint16_t)v;n->last_hb=t;break;
 case 0x6040: cw(n,(uint16_t)v,t);break;
 case 0x6060: if(v!=9)return 0x06090030;n->mode=9;break;
 case 0x60ff: if((int32_t)v < -1200 || (int32_t)v>1200)return 0x06090030;if(n->nmt!=5||n->state!=ST_ENABLED)return 0x08000022;n->target=(int32_t)v;break;
 default:return 0x06010002;
 }return 0;
}
int node_rx(Node*n,const Frame*f,uint32_t t,Frame*out){
 if(f->len>8)return 0;
 if(f->id==0 && f->len==2 && (f->data[1]==0 || f->data[1]==n->id)){
   switch(f->data[0]){case 1:n->nmt=5;break;
    case 2:case 128:n->nmt=f->data[0]==2?4:127;n->target=0;n->pending=0;if(n->state!=ST_FAULT)n->state=ST_DISABLED;break;
    case 129:case 130:{int sim=n->simulated;unsigned id=n->id;node_init(n,id,sim);n->last_hb=t;*out=node_boot(n);return 1;}
    default:break;}return 0;
 }
 if(f->id==0x200+n->id && f->len==6 && n->nmt==5){
   int32_t v=(int32_t)get(f->data+2);
   if(v < -1200||v>1200){node_fault(n,0xff02);return 0;}
   n->held_cw=get16(f->data);n->held_target=v;n->pending=1;return 0;
 }
 if(f->id==0x080 && f->len==0 && n->nmt==5){
   if(n->pending){cw(n,n->held_cw,t);n->target=n->state==ST_ENABLED?n->held_target:0;n->last_rpdo=t;n->pending=0;}
   *out=node_tpdo(n);return 1;
 }
 if(f->id!=0x600+n->id||f->len!=8||n->nmt==4)return 0;
 uint16_t idx=get16(f->data+1);uint32_t v=0,err=0;int sz=readod(n,idx,&v);uint8_t cmd=f->data[0];
 *out=(Frame){.id=(uint16_t)(0x580+n->id),.len=8,.data={0,f->data[1],f->data[2],f->data[3]}};
 if(!sz)err=0x06020000;
 else if(f->data[3])err=0x06090011;
 else if(cmd==0x40){out->data[0]=(uint8_t)(0x43|((4-sz)<<2));put(&out->data[4],v);}
 else if(cmd==0x23||cmd==0x2b||cmd==0x2f){
  int sent=4-((cmd>>2)&3);if(sent!=sz)err=0x06070010;
  else {v=get(f->data+4);if(sz==1)v&=0xff;else if(sz==2)v&=0xffff;err=writeod(n,idx,v,t);out->data[0]=0x60;}
 }else err=0x05040001;
 if(err){out->data[0]=0x80;put(out->data+4,err);}return 1;
}
int node_tick(Node*n,uint32_t t,Frame*out){
 if(n->state==ST_ENABLED && t-n->last_rpdo>100)node_fault(n,0x8130);
 if(n->heartbeat && t-n->last_hb>=n->heartbeat){n->last_hb=t;*out=(Frame){.id=(uint16_t)(0x700+n->id),.len=1,.data={n->nmt}};return 1;}return 0;
}
