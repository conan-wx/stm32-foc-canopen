#include <stdint.h>
extern unsigned long _estack,_sidata,_sdata,_edata,_sbss,_ebss;
/* Cortex-M4 only; all communication is polled, only SysTick uses an IRQ. */
void fw_main(void); void systick_isr(void);
static void halt(void){for(;;)__asm volatile("wfi");}
void Reset_Handler(void){unsigned long *s=&_sidata;for(unsigned long*d=&_sdata;d<&_edata;)*d++=*s++;for(unsigned long*d=&_sbss;d<&_ebss;)*d++=0;fw_main();halt();}
__attribute__((section(".vectors"),used)) const uintptr_t vectors[16]={
 (uintptr_t)&_estack,(uintptr_t)Reset_Handler,(uintptr_t)halt,(uintptr_t)halt,(uintptr_t)halt,(uintptr_t)halt,(uintptr_t)halt,0,0,0,0,(uintptr_t)halt,(uintptr_t)halt,0,(uintptr_t)halt,(uintptr_t)systick_isr};
void *memset(void*d,int c,__SIZE_TYPE__ n){unsigned char*p=d;while(n--)*p++=(unsigned char)c;return d;}
void *memcpy(void*d,const void*s,__SIZE_TYPE__ n){unsigned char*p=d;const unsigned char*q=s;while(n--)*p++=*q++;return d;}
