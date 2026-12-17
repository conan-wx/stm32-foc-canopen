#include "sil.h"
#include <stdint.h>
/* No MMIO. The evaluator stops at a named symbol in a two-segment memory map. */
static int local_errno;
int *__errno(void) { return &local_errno; }
__attribute__((noinline, used)) void sil_done(void){for(;;)__asm volatile("nop");}
void sil_main(void){sil_run();sil_done();}
void sil_unexpected_tick(void){for(;;)__asm volatile("nop");}
