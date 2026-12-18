#ifndef HOST_RECOVERY_H
#define HOST_RECOVERY_H
#include "servo.h"
/* Host sequencer for the project's fixed RPDO/TPDO mapping; no MCU linkage. */
typedef enum { LOCKED, RESET_FAULT, REQUEST_READY, REQUEST_ON, ENABLE_ZERO,
               AWAIT_COMMAND, RUNNING } MasterStage;
typedef struct {
    MasterStage stage;
    uint16_t status;
    uint8_t id, seen;
    uint32_t last_report;
    int32_t demand;
} RecoveryMaster;
void master_init(RecoveryMaster *, uint8_t id);
void master_report(RecoveryMaster *, const Frame *, uint32_t ms);
Frame master_cycle(RecoveryMaster *, uint32_t ms);
int master_authorize(RecoveryMaster *, uint32_t ms);
int master_command(RecoveryMaster *, int32_t rpm, uint32_t ms);
const char *master_stage_name(MasterStage);
#endif
