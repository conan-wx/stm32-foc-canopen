#ifndef SERVO_SIL_H
#define SERVO_SIL_H
#include <stdint.h>
enum { SIL_N=321, SIL_COLS=10, SIL_MAGIC=0x53494c33u };
typedef struct{int32_t ms, target_rpm, speed_mrpm, id_mA, iq_mA, command_mA, du_ppm, dv_ppm, dw_ppm, state;} SilRow;
typedef struct{
 uint32_t magic, count, bad_cycles, fault_us, reason, last_rpdo_us;
 SilRow samples[SIL_N];
} SilResult;
extern SilResult sil_result;
void sil_run(void);
#endif
