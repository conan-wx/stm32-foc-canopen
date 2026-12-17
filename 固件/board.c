/* B-G431B-ESC1 communication monitor. Cold reset defaults: HSI16, APB1 /1.
 * No timer, PWM, motor ADC or power-stage GPIO is configured by this image.
 * Register addresses: ST RM0440 FDCAN/RCC/GPIO, UM2516 table 4. */
#include "../程序源码/servo.h"
#define REG(a) (*(volatile uint32_t*)(uintptr_t)(a))
#define RCC(o) REG(0x40021000u+(o))
#define CAN(o) REG(0x40006400u+(o))
#define RAM(o) REG(0x4000a400u+(o))
#define GPIOA 0x48000000u
#define GPIOB 0x48000400u
#define GPIOC 0x48000800u
static volatile uint32_t ms;
volatile uint32_t tx_queue_drops, rx_format_drops, bus_off_events;
void systick_isr(void){ms++;}
static void fail_stop(void){for(;;)__asm volatile("wfi");}
static void field(uint32_t addr,unsigned bit,unsigned width,unsigned v){
 uint32_t m=((1u<<width)-1)<<bit;REG(addr)=(REG(addr)&~m)|(v<<bit);
}
static void af9(uint32_t port,unsigned pin){field(port+0x20+4*(pin/8),4*(pin%8),4,9);field(port,2*pin,2,2);}
static void wait_bit(uint32_t mask,int set){for(unsigned i=0;i<2000000;i++)if(!!(CAN(0x18)&mask)==set)return;fail_stop();}
static void init_can(void){
 /* Require cold-reset clock tree rather than guessing bus timings. */
 if((RCC(0x08)&0x0cu)!=0x04u || (RCC(0x08)&0x3ff0u)!=0)fail_stop();
 RCC(0x4c)|=7; (void)RCC(0x4c);
 REG(GPIOC+0x18)=(1u<<(11+16))|(1u<<(14+16)); /* SHDN low, local termination disconnected */
 field(GPIOC,22,2,1);field(GPIOC,28,2,1);
 af9(GPIOA,11);af9(GPIOB,9);
 field(0x40021088,24,2,2);RCC(0x58)|=1u<<25;(void)RCC(0x58);
 CAN(0x18)&=~(1u<<4);wait_bit(1u<<3,0);
 CAN(0x18)|=1;wait_bit(1,1);CAN(0x18)|=2;
 CAN(0x18)&=~((1u<<8)|(1u<<9)); /* Classic CAN only */
 /* 16 MHz PCLK1 / prescaler 2 / (1 + 13 + 2) = 500 kbit/s; SJW=2. */
 CAN(0x1c)=(1u<<25)|(1u<<16)|(12u<<8)|1u;
 CAN(0x80)=(2u<<2)|3u; /* all standard data frames -> FIFO0; reject ext. and remote */
 CAN(0xc0)=0;
 for(unsigned i=0;i<0x350;i+=4)RAM(i)=0;
 CAN(0x18)&=~1u;wait_bit(1,0);
}
static int read_frame(Frame*f){
 uint32_t stat=CAN(0x90);if(!(stat&15u))return 0;
 uint32_t gi=(stat>>8)&3u,base=0xb0+72*gi,h0=RAM(base),h1=RAM(base+4);
 unsigned dlc=(h1>>16)&15u;int ok=gi<3 && !(h0&0x60000000u) && !(h1&(1u<<21)) && dlc<=8;
 if(ok){f->id=(h0>>18)&0x7ff;f->len=dlc;for(unsigned i=0;i<dlc;i++)f->data[i]=(uint8_t)(RAM(base+8+4*(i/4))>>(8*(i%4)));}
 else rx_format_drops++;
 CAN(0x94)=gi;return ok;
}
static void send_frame(const Frame*f){
 uint32_t q=CAN(0xc4);if((q&(1u<<21))||f->len>8){tx_queue_drops++;return;}
 unsigned i=(q>>16)&3u;if(i>=3){tx_queue_drops++;return;}
 uint32_t base=0x278+72*i;RAM(base)=(uint32_t)f->id<<18;RAM(base+4)=(uint32_t)f->len<<16;
 for(unsigned w=0;w<2;w++){uint32_t v=0;for(unsigned b=0;b<4;b++){unsigned j=w*4+b;if(j<f->len)v|=(uint32_t)f->data[j]<<(8*b);}RAM(base+8+4*w)=v;}
 __asm volatile("dmb":::"memory");CAN(0xcc)=1u<<i;
}
void fw_main(void){
 /* Disable/clear all peripheral IRQs in case booted by a debugger. */
 for(unsigned i=0;i<3;i++){REG(0xe000e180u+4*i)=0xffffffff;REG(0xe000e280u+4*i)=0xffffffff;}
 REG(0xe000ed08)=0x08000000;init_can();
 REG(0xe000e014)=15999;REG(0xe000e018)=0;REG(0xe000e010)=7;
 Node n;node_init(&n,1,0);Frame o=node_boot(&n);send_frame(&o);
 for(;;){
  Frame f;if(CAN(0x44)&(1u<<7)){bus_off_events++;node_fault(&n,0x8140);fail_stop();}
  if(read_frame(&f)&&node_rx(&n,&f,ms,&o))send_frame(&o);
  if(node_tick(&n,ms,&o))send_frame(&o);
 }
}
