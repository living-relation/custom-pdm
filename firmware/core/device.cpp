#include "device.h"
#include "ch.hpp"
#include "hal.h"
#include "port.h"
#include "mcu_utils.h"
#include "device_config.h"
#include "config.h"
#include "param_protocol.h"
#include "config_handler.h"
#include "hw_devices.h"
#include "can.h"
#include "can_input.h"
#include "can_outputs.h"
#include "virtual_input.h"
#include "flasher.h"
#include "counter.h"
#include "condition.h"
#include "timer.h"
#include "math_block.h"
#include "mailbox.h"
#include "msg.h"
#include "error.h"
#include "request_msg.h"
#include "infomsg.h"
#include "status.h"
#if HAS_WIPERS > 0
#include "wiper/wiper.h"
#endif
#if HAS_STARTER_DISABLE > 0
#include "starter.h"
#endif
#if HAS_USB
#include "usb.h"
#endif
#if NUM_KEYPADS > 0
#include "keypad/keypad.h"
#endif
#if CAN_SLEEP
#include "sleep.h"
#endif
#include "safety.h" // custom-pdm (MCU_SAFETY): empty hooks on stock boards

CanInput canIn[NUM_CAN_INPUTS];
CanOutputs canOutputs;
VirtualInput virtIn[NUM_VIRT_INPUTS];
Flasher flasher[NUM_FLASHERS];
Counter counter[NUM_COUNTERS];
Condition condition[NUM_CONDITIONS];
#if NUM_TIMERS > 0
Timer timer[NUM_TIMERS];
#endif
#if NUM_MATH > 0
MathBlock mathBlock[NUM_MATH];
#endif
#if HAS_WIPERS > 0
Wiper wiper;
#endif
#if HAS_STARTER_DISABLE > 0
Starter starter;
#endif
#if NUM_KEYPADS > 0
Keypad keypad[NUM_KEYPADS];
#endif
#if PRO_FEATURES
LookupTable lookupTable[NUM_TABLES]; // custom-pdm (T1)
#endif

volatile DeviceState eState = DeviceState::Run;
float fState; //For var map
FatalErrorType eError = FatalErrorType::NoError;
#ifndef CCM_BSS
#define CCM_BSS
#endif
DeviceConfig stConfig CCM_BSS;
DeviceConfig stConfigTemp CCM_BSS; // Used for staging new config before applying
float *pVarMap[VAR_MAP_SIZE];

float fBattVolt;
float fTempSensor;
volatile bool bDeviceOverTemp;
volatile bool bDeviceCriticalTemp;
bool bBootloaderRequest;

void InitVarMap();
void CyclicUpdate();
void States();

#if HAS_EXT_TEMP_SENSOR && THERMAL_LIMIT_PARAMS
// custom-pdm: warn / critical decided here from the reading and the config limits, so a limit changed over
// CAN acts at once. The MCP9808 limit registers are written at every start and only drive the alert LED
// (not locked since the sleep fix, see MCP9808::Init); the flag rules follow the MCP9808 data sheet: over warn
// when T > limit, critical when T >= limit, each clears only below limit - hysteresis.
// Critical soon (Dan s11c): T >= critical - margin and not critical; clears below critical - margin - 1.5 C (the warn
// hysteresis) or when critical is reached. The three flags go out in every cyclic msg 3 (byte 7, GetThermalFlags).
static bool bWarn = false;
static bool bCritSoon = false;
static void UpdateBoardTempLimits(float fTemp)
{
    const float fWarn = stConfig.stDevice.nTempWarn;
    const float fCrit = stConfig.stDevice.nTempCrit;
    const float fCritHyst = stConfig.stDevice.nTempCritHyst;

    if (fTemp > fWarn)
        bWarn = true;
    else if (fTemp < fWarn - BOARD_TEMP_WARN_HYST)
        bWarn = false;

    if (fTemp >= fCrit)
        bDeviceCriticalTemp = true;
    else if (fTemp < fCrit - fCritHyst)
        bDeviceCriticalTemp = false;

    const float fSoon = fCrit - stConfig.stDevice.nTempCritSoonMargin;
    if (bDeviceCriticalTemp || stConfig.stDevice.nTempCritSoonMargin == 0)
        bCritSoon = false;
    else if (fTemp >= fSoon)
        bCritSoon = true;
    else if (fTemp < fSoon - BOARD_TEMP_WARN_HYST)
        bCritSoon = false;

    bDeviceOverTemp = bWarn || bDeviceCriticalTemp;
}

// custom-pdm: a failed I2C read is "no reading": fTempSensor and the warn / critical state keep their last valid
// values, so a missing reading never trips or clears critical. Failures in a row are counted; from
// TEMP_SENSOR_FAIL_LIMIT on, one CAN error message (src TempSensor) goes out (comms/infomsg.cpp) and the temperature
// inside the STM32 takes over, a few degrees warmer than the board: the heat protection never runs on an old number.
// A sensor that does not answer at start-up is no reason to stay off (stock: fatal error, all outputs dead): the board
// starts on the STM32 temperature and tries the sensor again every round.
// Readings in the first TEMP_SENSOR_SETTLE_MS after Init are skipped: after a wake-up the ambient register still
// holds the value from before sleep until the first conversion (tCONV 30 ms typ at 0.5 C, DS25095A Table 1-1).
static uint32_t nTempSensorFails;
static uint32_t nTempSensorStart;
static bool bTempSensorSettled;
static bool bTempSensorReady;

static void TempSensorFailed()
{
    if (nTempSensorFails < 0xFFFF)
        nTempSensorFails++;
    if (nTempSensorFails < TEMP_SENSOR_FAIL_LIMIT)
        return;
    fTempSensor = GetTemperature();
    UpdateBoardTempLimits(fTempSensor);
}

static bool InitTempSensor()
{
    bTempSensorReady = tempSensor.Init(stConfig.stDevice.nTempWarn, stConfig.stDevice.nTempCrit);
    nTempSensorStart = SYS_TIME; // conversion (re)starts now
    bTempSensorSettled = false;
    return bTempSensorReady;
}

static void UpdateBoardTemp()
{
    float fTemp;

    if (!bTempSensorReady)
    {
        // ReadTemp first: it also restarts a driver that a bus time-out left locked
        if (!tempSensor.ReadTemp(&fTemp) || !InitTempSensor())
            TempSensorFailed();
        return;
    }

    if (!bTempSensorSettled)
    {
        if ((uint32_t)(SYS_TIME - nTempSensorStart) < TEMP_SENSOR_SETTLE_MS)
            return;
        bTempSensorSettled = true;
    }

    if (!tempSensor.ReadTemp(&fTemp))
    {
        TempSensorFailed();
        return;
    }

    nTempSensorFails = 0;
    fTempSensor = fTemp;
    UpdateBoardTempLimits(fTemp);
}

uint16_t GetTempSensorFails() { return (uint16_t)nTempSensorFails; }
uint16_t GetTempSensorErrors() { return (uint16_t)tempSensor.GetErrors(); }
bool GetCritSoonTemp() { return bCritSoon; }
uint8_t GetThermalFlags() { return (bWarn ? 1U : 0U) | (bCritSoon ? 2U : 0U) | (bDeviceCriticalTemp ? 4U : 0U); }
#endif

#if PRO_FEATURES
static_assert(NUM_OUTPUTS <= 8, "msg 3 has 8 open-load bits");
static_assert(NUM_CAN_INPUTS <= 63, "msg 3 has 6 bits for the CAN input number");
uint8_t GetOpenLoadFlags()
{
    uint8_t nFlags = 0;
    for (uint8_t i = 0; i < NUM_OUTPUTS; i++)
        nFlags |= (pf[i].fUndercurrent != 0 ? 1U : 0U) << i;
    return nFlags;
}

uint8_t GetLostCanInput()
{
    for (uint8_t i = 0; i < NUM_CAN_INPUTS; i++)
        if (canIn[i].IsLost())
            return i + 1;
    return 0;
}
#endif

#if PRO_FEATURES && NUM_OUTPUTS > 0
// custom-pdm: a PWM output's current can only be read inside its pulse. This loop and the PWM timers run from one crystal: with a
// loop of 2.0 or 2.5 ms and a PWM of 100 or 400 Hz the reading falls on the same spot of every period, and when that is the pause
// an overload is never seen. So while an output runs PWM each round waits 0 to 0.9 ms longer, at random.
static uint32_t LoopShift()
{
    static uint16_t nRandom = 1;
    bool bPwm = false;
    for (uint8_t i = 0; i < NUM_OUTPUTS; i++)
        bPwm |= pf[i].IsPwmEnabled() && pf[i].GetState() == ProfetState::On;
    if (!bPwm)
        return 0;
    nRandom = (nRandom >> 1) ^ ((nRandom & 1) ? 0xB400 : 0); // 16-bit LFSR, never 0
    return (nRandom % 10) * 100;
}
#endif

struct DeviceThread : chibios_rt::BaseStaticThread<DEVICE_THREAD_STACK>
{
    void main()
    {
        setName("DeviceThread");

        while (true)
        {
            LockConfig();
            CyclicUpdate();
            States();
            UnlockConfig();
            #if MCU_SAFETY
            SafetyService(); // custom-pdm: watchdog refresh once every essential thread has run
            #endif
            #if PRO_FEATURES && NUM_OUTPUTS > 0
            chThdSleepMicroseconds(2000 + LoopShift());
            #else
            chThdSleepMilliseconds(2);
            #endif
        }
    }
};
static DeviceThread deviceThread;

#if (HAS_BATT_VOLT_SENSE || HAS_EXT_TEMP_SENSOR)
#if THERMAL_LIMIT_PARAMS
// custom-pdm: the sensor read with its fault handling goes deeper than the stock one: 596 of the 640 bytes that 256
// gives (tools_custom/stack_check.py)
#define SLOW_THREAD_STACK 512
#else
#define SLOW_THREAD_STACK 256
#endif
struct SlowThread : chibios_rt::BaseStaticThread<SLOW_THREAD_STACK>
{
    void main()
    {
        setName("SlowThread");

        while (true)
        {
            //=================================================================
            // Perform tasks that don't need to be done every cycle here
            //=================================================================
            SAFETY_CHECKIN(Slow); // custom-pdm (MCU_SAFETY)

            #if HAS_BATT_VOLT_SENSE
            fBattVolt = GetBattVolt();
            #endif

            // Temp sensor is I2C, takes a while to read
            // Don't want to slow down main thread
            #if HAS_EXT_TEMP_SENSOR && THERMAL_LIMIT_PARAMS
            UpdateBoardTemp();
            #elif HAS_EXT_TEMP_SENSOR
            fTempSensor = tempSensor.GetTemp();
            bDeviceOverTemp = tempSensor.OverTempLimit();
            bDeviceCriticalTemp = tempSensor.CritTempLimit();
            #endif

            // palToggleLine(LINE_E2);
            chThdSleepMilliseconds(250);
        }
    }
};
static SlowThread slowThread;
static chibios_rt::ThreadReference slowThreadRef;
#endif

void InitDevice()
{
    #if MCU_SAFETY
    SafetyWdgStart(); // custom-pdm: independent watchdog from here on (core/safety.h)
    #endif

    #if HAS_SE_LEDS
    Error::Initialize(&statusLed, &errorLed);
    #endif

    InitVarMap(); // Set val pointers

    #if HAS_I2C1 && MCU_SAFETY
    I2cBusRestart(); // custom-pdm: a chip may still hold the bus from before the reset; a dead bus shows in InitConfig
    #elif HAS_I2C1
    if (i2cStart(&I2CD1, &i2cConfig) != HAL_RET_SUCCESS)
        Error::SetFatalError(FatalErrorType::ErrI2C, MsgSrc::Init);
    #endif

    #if HAS_I2C2
    if (i2cStart(&I2CD2, &i2cConfig) != HAL_RET_SUCCESS)
        Error::SetFatalError(FatalErrorType::ErrI2C, MsgSrc::Init);
    #endif

    InitConfig();

    ApplyAllConfig();

    InitParamThread();

    if (InitAdc() != HAL_RET_SUCCESS)
        Error::SetFatalError(FatalErrorType::ErrADC, MsgSrc::Init);

    #if MCU_SAFETY
    // custom-pdm: no current readings = no overload protection: the outputs stay off
    if (!SafetyAdcRuns())
        Error::SetFatalError(FatalErrorType::ErrADC, MsgSrc::Init);
    // custom-pdm: brown-out level 3 in the option bytes (once; resets the MCU after the write). Outputs are all off
    // and CAN is not started yet.
    SafetyBoot(GetBattVolt);
    #endif
        
    if (InitCan(&stConfig.stDevice) != HAL_RET_SUCCESS) // Starts CAN threads
        Error::SetFatalError(FatalErrorType::ErrCAN, MsgSrc::Init);

    #if HAS_USB
    if (InitUsb() != HAL_RET_SUCCESS) // Starts USB threads
        Error::SetFatalError(FatalErrorType::ErrUSB, MsgSrc::Init);
    #endif

    #if HAS_EXT_TEMP_SENSOR
    #if THERMAL_LIMIT_PARAMS
    // After InitConfig: the chip gets the stored limits (alert LED only; left unlocked so sleep can shut it down,
    // see MCP9808::Init) and returns to continuous conversion. No answer: start anyway, see UpdateBoardTemp
    float fTemp;
    if (!InitTempSensor() && !(tempSensor.ReadTemp(&fTemp) && InitTempSensor()))
    {
        nTempSensorFails = TEMP_SENSOR_FAIL_LIMIT - 1;
        TempSensorFailed();
    }
    #else
    if (!tempSensor.Init(BOARD_TEMP_WARN, BOARD_TEMP_CRIT))
        Error::SetFatalError(FatalErrorType::ErrTempSensor, MsgSrc::Init);
    #endif
    #endif

    #if NUM_KEYPADS > 0
    Keypad::InitThread(keypad);
    #endif

    InitInfoMsgs();

    #if MCU_SAFETY
    SafetyReportBoot(); // custom-pdm: watchdog / brown-out reset, BOR level not set yet
    #endif

    #if CAN_SLEEP
    palClearLine(LINE_CAN_STANDBY);
    #endif

    #if (HAS_BATT_VOLT_SENSE || HAS_EXT_TEMP_SENSOR)
    slowThreadRef = slowThread.start(NORMALPRIO);
    #endif

    deviceThread.start(NORMALPRIO);
}

void States()
{
    // custom-pdm (THERMAL_LIMIT_PARAMS): critical temperature is not fatal; CyclicUpdate holds every output
    // (except the critical-exempt ones, param 0x7F00 sub 3) off while bDeviceCriticalTemp is set and they follow their inputs again once it clears.
    #if HAS_EXT_TEMP_SENSOR && !THERMAL_LIMIT_PARAMS
    if (bDeviceCriticalTemp)
    {
        #if NUM_OUTPUTS > 0
        //Turn off all outputs
        for (uint8_t i = 0; i < NUM_OUTPUTS; i++)
            pf[i].ForceOff();
        #endif

        Error::SetFatalError(FatalErrorType::ErrTemp, MsgSrc::State_Overtemp);
    }
    #endif

    if (eState == DeviceState::Run)
    {
        #if HAS_EXT_TEMP_SENSOR
        if (bDeviceOverTemp)
            eState = DeviceState::OverTemp;
        #endif

        #if NUM_OUTPUTS > 0
        if (GetAnyOvercurrent() && !GetAnyFault())
        {
            statusLed.Blink();
            errorLed.Solid(false);
        }

        if (GetAnyFault())
        {
            statusLed.Blink();
            errorLed.Solid(true);
        }

        if (!GetAnyOvercurrent() && !GetAnyFault())
        {
            statusLed.Solid(true);
            errorLed.Solid(false);
        }
        #endif
    }

    #if HAS_EXT_TEMP_SENSOR
    if (eState == DeviceState::OverTemp)
    {
        statusLed.Blink();
        errorLed.Blink();

        if (!bDeviceOverTemp)
            eState = DeviceState::Run;
    }
    #endif

    #if CAN_SLEEP
    if (CheckEnterSleep())
    {
        statusLed.Solid(false);
        errorLed.Solid(false);
        eState = DeviceState::Sleep;
    }

    if (eState == DeviceState::Sleep)
    {
        EnterSleep();
    }
    #endif

    if (eState == DeviceState::Error)
    {
        // Not required?

        #if NUM_OUTPUTS > 0
        //Turn off all outputs
        for (uint8_t i = 0; i < NUM_OUTPUTS; i++)
            pf[i].ForceOff();
        #endif

        Error::SetFatalError(eError, MsgSrc::State_Error);
    }

    CheckInfoMsgs();

    fState = static_cast<float>(eState);
}

void CyclicUpdate()
{
    CANRxFrame rxMsg;
    uint8_t nBus;

    while (FetchRxFrame(&rxMsg, &nBus) == MSG_OK)
    {
        for (uint8_t i = 0; i < NUM_CAN_INPUTS; i++)
            canIn[i].CheckMsg(rxMsg, nBus);

        #if NUM_KEYPADS > 0
        for (uint8_t i = 0; i < NUM_KEYPADS; i++)
            keypad[i].CheckMsg(rxMsg, nBus);
        #endif
    }

    //=========================================================================
    // Inputs, then logic, then outputs
    //=========================================================================
    #if NUM_DIG_INPUTS > 0
    for (uint8_t i = 0; i < NUM_DIG_INPUTS; i++)
        digIn[i].Update();
    #endif

    #if NUM_ANALOG_INPUTS > 0
    for (uint8_t i = 0; i < NUM_ANALOG_INPUTS; i++)
        analogIn[i].Update();
    #endif

    #if NUM_CAN_INPUTS > 0
    for (uint8_t i = 0; i < NUM_CAN_INPUTS; i++)
        canIn[i].CheckTimeout();
    #endif

    #if NUM_VIRT_INPUTS > 0
    for (uint8_t i = 0; i < NUM_VIRT_INPUTS; i++)
        virtIn[i].Update();
    #endif

    #if HAS_WIPERS
    wiper.Update();
    #endif

    #if HAS_STARTER_DISABLE
    starter.Update();
    #endif

    #if NUM_FLASHERS > 0
    for (uint8_t i = 0; i < NUM_FLASHERS; i++)
        flasher[i].Update(SYS_TIME);
    #endif

    #if NUM_COUNTERS > 0
    for (uint8_t i = 0; i < NUM_COUNTERS; i++)
        counter[i].Update();
    #endif

    // Before the conditions, so a condition can compare a math result
    #if NUM_MATH > 0
    for (uint8_t i = 0; i < NUM_MATH; i++)
        mathBlock[i].Update();
    #endif

    #if PRO_FEATURES
    // custom-pdm (T1): after the math blocks (a table can read a math result), before conditions / outputs
    for (uint8_t i = 0; i < NUM_TABLES; i++)
        lookupTable[i].Update();
    #endif

    #if NUM_CONDITIONS > 0    
    for (uint8_t i = 0; i < NUM_CONDITIONS; i++)
        condition[i].Update();
    #endif

    // After the conditions, so a timer can be driven by one
    #if NUM_TIMERS > 0
    for (uint8_t i = 0; i < NUM_TIMERS; i++)
        timer[i].Update();
    #endif

    #if NUM_KEYPADS > 0
    for (uint8_t i = 0; i < NUM_KEYPADS; i++)
        keypad[i].Update();
    #endif

    //=========================================================================
    // Outputs last, so they act on this cycle's inputs and logic
    //=========================================================================
    #if PRO_FEATURES
    // custom-pdm (P3, MoTeC Master Retry): on the rising edge of the master retry var (0x7F00 sub 6; var 0 = always
    // false = off) every output in Overcurrent or Fault goes to Off with its trip count cleared, then follows its
    // input again. Edge only: a var held high clears once, so a stuck input cannot keep retrying a short.
    {
        static bool bMasterRetryLast = false;
        const bool bMasterRetry = *pVarMap[stConfig.stDevice.nMasterRetryInput] != 0;
        if (bMasterRetry && !bMasterRetryLast)
            for (uint8_t i = 0; i < NUM_OUTPUTS; i++)
                pf[i].MasterRetry();
        bMasterRetryLast = bMasterRetry;
    }
    #endif

    #if NUM_OUTPUTS > 0
    // Two passes so dual-channel DSEL settles once per pass instead of once per output
    for (uint8_t nPass = 0; nPass < 2; nPass++)
    {
        bool bDual = false;
        for (uint8_t i = 0; i < NUM_OUTPUTS; i++)
        {
            if (pf[i].GetDselPass() == nPass && pf[i].IsDualChannel())
            {
                pf[i].SelectDsel();
                bDual = true;
            }
        }

        if (bDual)
            chThdSleepMicroseconds(DSEL_SETTLE_US);

        for (uint8_t i = 0; i < NUM_OUTPUTS; i++)
        {
            if (pf[i].GetDselPass() == nPass)
                #if HAS_EXT_TEMP_SENSOR && THERMAL_LIMIT_PARAMS
                // custom-pdm: critical holds every output off except the ones in the exempt mask (Dan s10b: the fan output)
                pf[i].Update(starter.fVal[i] && !(bDeviceCriticalTemp && !((stConfig.stDevice.nCritExemptMask >> i) & 1U)));
                #else
                pf[i].Update(starter.fVal[i]);
                #endif
        }
    }
    #endif

    #if NUM_DIG_OUTPUTS > 0
    for (uint8_t i = 0; i < NUM_DIG_OUTPUTS; i++)
        digOut[i].Update();
    #endif

    #if NUM_CAN_OUTPUTS > 0
    canOutputs.Update();
    #endif

    #if HAS_NEOPIXELS
    UpdateNeopixels();
    #endif
}

void InitVarMap()
{
    uint16_t index = 0;
    
    //System vars
    pVarMap[index++] = const_cast<float*>(&ALWAYS_FALSE);
    pVarMap[index++] = const_cast<float*>(&ALWAYS_TRUE);
    pVarMap[index++] = &fState; 
    #if HAS_EXT_TEMP_SENSOR
    pVarMap[index++] = &fTempSensor;
    #endif
    #if HAS_BATT_VOLT_SENSE
    pVarMap[index++] = &fBattVolt;
    #endif

    #if NUM_DIG_INPUTS > 0
    for (uint8_t i = 0; i < NUM_DIG_INPUTS; i++)
        pVarMap[index++] = &digIn[i].fVal;
    #endif

    #if NUM_DIG_OUTPUTS > 0
    for (uint8_t i = 0; i < NUM_DIG_OUTPUTS; i++)
        pVarMap[index++] = &digOut[i].fVal;
    #endif

    #if NUM_ANALOG_INPUTS > 0
    for (uint8_t i = 0; i < NUM_ANALOG_INPUTS; i++)
    {
        pVarMap[index++] = &analogIn[i].fVal;
        pVarMap[index++] = &analogIn[i].fValMillivolts;
        pVarMap[index++] = &analogIn[i].fRotaryPos;
        pVarMap[index++] = &analogIn[i].fSwitchVal;
    }
    #endif

    #if NUM_CAN_INPUTS > 0
    for (uint8_t i = 0; i < NUM_CAN_INPUTS; i++)
    {
        pVarMap[index++] = &canIn[i].fOutput;
        pVarMap[index++] = &canIn[i].fVal;
    }
    #endif

    #if NUM_VIRT_INPUTS > 0
    for (uint8_t i = 0; i < NUM_VIRT_INPUTS; i++)
    {
        pVarMap[index++] = &virtIn[i].fVal;
    }
    #endif

    #if NUM_OUTPUTS > 0
    // Outputs
    for (uint8_t i = 0; i < NUM_OUTPUTS; i++)
    {
        pVarMap[index++] = &pf[i].fOutput;
        pVarMap[index++] = &pf[i].fCurrent;
        pVarMap[index++] = &pf[i].fOvercurrent;
        pVarMap[index++] = &pf[i].fFault;
    }
    #endif

    #if NUM_FLASHERS > 0
    // Flashers
    for (uint8_t i = 0; i < NUM_FLASHERS; i++)
    {
        pVarMap[index++] = &flasher[i].fVal;
    }
    #endif

    #if NUM_CONDITIONS > 0
    // Conditions
    for (uint8_t i = 0; i < NUM_CONDITIONS; i++)
    {
        pVarMap[index++] = &condition[i].fVal;
    }
    #endif

    #if NUM_COUNTERS > 0
    // Counters
    for (uint8_t i = 0; i < NUM_COUNTERS; i++)
    {
        pVarMap[index++] = &counter[i].fVal;
    }
    #endif

    #if HAS_WIPERS > 0
    // Wiper
    pVarMap[index++] = &wiper.fSlowOut;
    pVarMap[index++] = &wiper.fFastOut;
    pVarMap[index++] = &wiper.fParkOut;
    pVarMap[index++] = &wiper.fInterOut;
    pVarMap[index++] = &wiper.fWashOut;
    pVarMap[index++] = &wiper.fSwipeOut;
    #endif

    #if NUM_KEYPADS > 0
    // Keypads
    for (uint8_t i = 0; i < NUM_KEYPADS; i++)
    {
        for (uint8_t j = 0; j < KEYPAD_MAX_BUTTONS; j++)
        {
            pVarMap[index++] = &keypad[i].fButtonVal[j];
        }

        for (uint8_t j = 0; j < KEYPAD_MAX_DIALS; j++)
        {
            pVarMap[index++] = &keypad[i].fDialVal[j];
        }

        for (uint8_t j = 0; j < KEYPAD_MAX_ANALOG_INPUTS; j++)
        {
            pVarMap[index++] = &keypad[i].fAnalogVal[j];
        }
    }
    #endif

    #if NUM_TIMERS > 0
    for (uint8_t i = 0; i < NUM_TIMERS; i++)
    {
        pVarMap[index++] = &timer[i].fVal;
        pVarMap[index++] = &timer[i].fRunning;
    }
    #endif

    #if NUM_MATH > 0
    for (uint8_t i = 0; i < NUM_MATH; i++)
        pVarMap[index++] = &mathBlock[i].fVal;
    #endif

    for (uint8_t i = 0; i < NUM_DIG_INPUTS; i++)
    {
        pVarMap[index++] = &digIn[i].fDuty;
        pVarMap[index++] = &digIn[i].fFreq;
    }

    #if PRO_FEATURES
    // custom-pdm: at the end, so every stock var index stays the same (VAR_MAP_PRO_VARS in port.h)
    for (uint8_t i = 0; i < NUM_TABLES; i++)
        pVarMap[index++] = &lookupTable[i].fVal;     // T1 table outputs
    for (uint8_t i = 0; i < NUM_OUTPUTS; i++)
        pVarMap[index++] = &pf[i].fUndercurrent;     // P2 undercurrent (open-load) flags
    #endif

    //VarMap size must match the expected size
    if (index != VAR_MAP_SIZE)
        Error::SetFatalError(FatalErrorType::ErrVarMap, MsgSrc::Init);

}