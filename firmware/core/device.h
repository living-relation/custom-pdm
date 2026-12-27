#pragma once

#include "enums.h"
#include "config.h"
#include "status.h"

class CanInput;
class CanOutputs;
class VirtualInput;
class Flasher;
class Counter;
class Condition;

#if NUM_TIMERS > 0
class Timer;
#endif
#if NUM_MATH > 0
class MathBlock;
#endif
#if NUM_DIG_INPUTS > 0
class Digital_Input;
#endif
#if NUM_OUTPUTS > 0
class Profet;
#endif
#if HAS_WIPERS
class Wiper;
#endif
#if HAS_STARTER_DISABLE
class Starter;
#endif
#if NUM_KEYPADS > 0
class Keypad;
#endif
#if NUM_DIG_OUTPUTS > 0
class Digital_Output;
#endif
#if NUM_ANALOG_INPUTS > 0
class Analog_Input;
#endif


extern CanInput canIn[NUM_CAN_INPUTS];
extern CanOutputs canOutputs;
extern VirtualInput virtIn[NUM_VIRT_INPUTS];
extern Flasher flasher[NUM_FLASHERS];
extern Counter counter[NUM_COUNTERS];
extern Condition condition[NUM_CONDITIONS];
#if NUM_TIMERS > 0
extern Timer timer[NUM_TIMERS];
#endif
#if NUM_MATH > 0
extern MathBlock mathBlock[NUM_MATH];
#endif

#if NUM_DIG_INPUTS > 0
extern Digital_Input digIn[NUM_DIG_INPUTS];
#endif
#if NUM_OUTPUTS > 0
extern Profet pf[NUM_OUTPUTS];
#endif
#if HAS_WIPERS
extern Wiper wiper;
#endif
#if HAS_STARTER_DISABLE
extern Starter starter;
#endif
#if NUM_KEYPADS > 0
extern Keypad keypad[NUM_KEYPADS];
#endif
#if NUM_DIG_OUTPUTS > 0
extern Digital_Output digOut[NUM_DIG_OUTPUTS];
#endif
#if NUM_ANALOG_INPUTS > 0
extern Analog_Input analogIn[NUM_ANALOG_INPUTS];
#endif

extern DeviceConfig stConfig;
extern DeviceConfig stConfigTemp; // Used for staging new config before applying
extern float *pVarMap[VAR_MAP_SIZE];

extern volatile DeviceState eState;
extern volatile bool bDeviceOverTemp;
extern volatile bool bDeviceCriticalTemp;

#if HAS_EXT_TEMP_SENSOR
extern float fTempSensor;
#if THERMAL_LIMIT_PARAMS
uint16_t GetTempSensorFails();  // MCP9808 reads failed in a row (0 after a good read)
uint16_t GetTempSensorErrors(); // ChibiOS I2C error flags of the last failed transfer
bool GetCritSoonTemp();         // within the critical-soon margin below critical, not yet critical (Dan s11c)
uint8_t GetThermalFlags();      // bit 0 over warn, bit 1 critical soon, bit 2 critical (cyclic msg 3 byte 7)
#endif
#endif
#if HAS_BATT_VOLT_SENSE
extern float fBattVolt;
#endif

#if HAS_USB
void CheckBootloaderRequest();
#endif

#if PRO_FEATURES
// custom-pdm: seen by the PC tool and the ECU without any setup, in the free bits of cyclic msg 3
uint8_t GetOpenLoadFlags();     // bit i = output i + 1 is on and draws less than its minimum current (P2; bytes 6 / 7 bits 4-7)
uint8_t GetLostCanInput();      // lowest CAN input whose time-out has run out, 1-32; 0 = none (byte 4 bits 2-7)
#endif

void InitDevice();