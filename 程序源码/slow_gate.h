#ifndef HOST_SLOW_GATE_H
#define HOST_SLOW_GATE_H
#include "recovery.h"
/* Host-only policy for an ordered simulation transport. Same-ms duplicates do not count. */
enum { SLOW_PERIOD_MS=10, SLOW_MAX_AGE_MS=30, SLOW_RPM=30, SLOW_COUNT=5 };
typedef enum { G_IDLE,G_OBSERVING,G_HANDSHAKE,G_RELEASED } GateState;
typedef struct { RecoveryMaster m; GateState phase; unsigned count; } SlowGate;
void gate_init(SlowGate*,uint8_t);
int gate_permit(SlowGate*,uint32_t);
int gate_report(SlowGate*,const Frame*,uint32_t);
Frame gate_cycle(SlowGate*,uint32_t);
int gate_command(SlowGate*,int32_t,uint32_t);
const char*gate_name(GateState);
#endif
