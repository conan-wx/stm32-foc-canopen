#ifndef SERVO_FEEDBACK_H
#define SERVO_FEEDBACK_H

#include <stdint.h>
enum { FEEDBACK_SLOTS=1024, FEEDBACK_MAX_DELAY=800 };

typedef struct { double angle_rad, rpm; } EncoderSample;
typedef struct {
 EncoderSample slots[FEEDBACK_SLOTS];
 double offset_rad, jitter_peak_rad;
 unsigned angle_delay, speed_delay;
 uint32_t seed;
} EncoderFault;

/* The ring includes the current sample. Before first sample, history is at rest.
 * Angles are unwrapped, so crossing 2π is not a false step in delayed data. */
static inline EncoderSample observe(EncoderFault *e,unsigned tick,double angle,double rpm){
 unsigned here=tick%FEEDBACK_SLOTS;
 e->slots[here]=(EncoderSample){angle,rpm};
 const double theta=e->slots[(here+FEEDBACK_SLOTS-e->angle_delay)%FEEDBACK_SLOTS].angle_rad;
 const double speed=e->slots[(here+FEEDBACK_SLOTS-e->speed_delay)%FEEDBACK_SLOTS].rpm;
 uint32_t x=e->seed;
 x^=x<<13; x^=x>>17; x^=x<<5;
 e->seed=x;
 const double unit=(double)(x>>8)/8388607.5-1.0;
 return (EncoderSample){theta+e->offset_rad+e->jitter_peak_rad*unit,speed};
}
#endif
