#include "sleep.h"
#include "device.h"
#include "port.h"
#include "can.h"
#include "usb.h"
#include "status.h"
#include "mcu_utils.h"
#include "device_config.h"
#if SLEEP_LOW_POWER
#include "hw_devices.h"
#endif
#if WAKE_INPUT_PARAM
#include "infomsg.h"
#endif
#include "safety.h" // custom-pdm (MCU_SAFETY)

#if CAN_SLEEP
// Static variables that were in pdm.cpp
static uint8_t nNumOutputsOn;
static uint8_t nLastNumOutputsOn;
static uint32_t nAllOutputsOffTime;
static bool bLastUsbConnected;
static uint32_t nUsbDisconnectedTime;

// External variables from pdm.cpp that we need access to
extern DeviceConfig stConfig;
bool bSleepRequest;
extern Profet pf[NUM_OUTPUTS];

#if PRO_FEATURES
// custom-pdm: with "always on" or a switch the wrong way round as force-sleep input, a board fell asleep in the instant it
// started, each time and with a USB cable in it too: it could never be set right again. So that input puts it to sleep only
// 3 s after the start and after the last word from the PC tool, and never with USB connected. Until then it is silent on CAN
// (but for answers to the tool): its status messages would wake the other boards, and theirs this one, without end.
static constexpr int32_t TOOL_WAIT_MS = 3000;
static uint32_t nLastToolTime;
static bool bToolSeen;
void NoteToolRequest()
{
    nLastToolTime = SYS_TIME;
    bToolSeen = true;
}

// The PC tool is at work: a USB cable is in, or it asked for something in the last 3 s. "Mute CAN" waits for it (comms/can.cpp)
bool ToolAtWork()
{
    return GetUsbConnected() || (bToolSeen && static_cast<int32_t>(SYS_TIME - nLastToolTime) <= TOOL_WAIT_MS);
}

static bool ForcedSleep()
{
    static bool bStarted, bQuiet;
    if (!bStarted)
    {
        bStarted = true;
        nLastToolTime = SYS_TIME;
    }
    const bool bForced = *pVarMap[stConfig.stDevice.nForceSleepInput];
    const bool bWait = GetUsbConnected() || (static_cast<int32_t>(SYS_TIME - nLastToolTime) <= TOOL_WAIT_MS);
    const bool bQuietNow = bForced && !GetUsbConnected();
    if (bQuietNow != bQuiet)
    {
        bQuiet = bQuietNow;
        SetCanTxQuiet(bQuiet);
    }
    return bForced && !bWait;
}
#endif

bool CheckEnterSleep()
{
    bool bEnterSleep = false;

    // Count number of outputs on
    nNumOutputsOn = 0;
    for (int i = 0; i < NUM_OUTPUTS; i++)
    {
#if PRO_FEATURES
        // custom-pdm: an output that tripped for good is off. Stock counted it as on: one blown lamp kept the board awake with the
        // car parked, until the battery was flat. The wake-up is a start, so the output gets its next try then
        if (GetOutputState(i) == ProfetState::Fault)
            continue;
#endif
        if (GetOutputState(i) != ProfetState::Off)
            nNumOutputsOn++;
    }

    // All outputs just turned off, save time - wait SLEEP_TIMEOUT before sleep
    if ((nNumOutputsOn == 0) && (nLastNumOutputsOn > 0))
    {
        nAllOutputsOffTime = SYS_TIME;
    }
    nLastNumOutputsOn = nNumOutputsOn;

    //USB disconnected, save time - wait SLEEP_TIMEOUT before sleep
    if (!GetUsbConnected() && bLastUsbConnected)
        nUsbDisconnectedTime = SYS_TIME;

    bLastUsbConnected = GetUsbConnected();

    // CAN Rx thread can stamp a time slightly after SYS_TIME was read here,
    // so treat a negative (signed) difference as 0. Wrap-safe.
    int32_t nCanRxDiff = static_cast<int32_t>(SYS_TIME - GetLastCanRxTime());
    uint32_t nCanRxIdleTime = (nCanRxDiff > 0) ? nCanRxDiff : 0;

    // No outputs on, no CAN msgs received and no USB connected
    // Go to sleep after timeout
    bEnterSleep = stConfig.stDevice.bSleepEnabled &&
                  (nNumOutputsOn == 0) &&
                  (nLastNumOutputsOn == 0) &&
                  !GetUsbConnected() &&
                  ((SYS_TIME - nUsbDisconnectedTime) > SLEEP_TIMEOUT) &&
                  ((SYS_TIME - nAllOutputsOffTime) > SLEEP_TIMEOUT) &&
                  (nCanRxIdleTime > SLEEP_TIMEOUT);

    #if PRO_FEATURES
    return ForcedSleep() || bEnterSleep || bSleepRequest;
    #else
    return bEnterSleep || bSleepRequest || *pVarMap[stConfig.stDevice.nForceSleepInput];
    #endif
}

void EnableLineEventWithPull(ioline_t line, InputPull pull) 
{
    uint32_t eventMode = PAL_EVENT_MODE_BOTH_EDGES;
    
    switch(pull) {
        case InputPull::Up:
            eventMode |= PAL_STM32_PUPDR_PULLUP;
            break;
        case InputPull::Down:
            eventMode |= PAL_STM32_PUPDR_PULLDOWN;
            break;
        default:
            eventMode |= PAL_STM32_PUPDR_FLOATING;
            break;
    }
    
    palEnableLineEvent(line, eventMode);
}

#if WAKE_INPUT_PARAM
// custom-pdm (Dan B2). An EXTI line number serves one port only: arming a second pin with the same pin number
// moves the line to it and the first pin stops waking (ChibiOS 879cf757 hal_pal_lld.c, asserts off). EnterSleep
// arms the inputs first and CAN RX / USB D+ / D- after them, so an input on one of those line numbers would never
// wake. Refused (bit i = input i): an input on the CAN RX, USB D+ or USB D- line number, and every input of a pair
// that shares a line number. Custom boards: A IN_1 PA10 / IN_3 PC10, IN_4 PC11 = USB D- PA11; B IN_1 PA10 /
// B_IN9 PC10, B_IN10 PC11 = USB D- PA11. The CAN RX line counts even while CAN wake is off (no custom input uses it).
uint16_t WakeInputMaskBadBits(uint32_t mask)
{
    const uint32_t nOtherWake = (1U << PAL_PAD(LINE_CAN_RX)) | (1U << PAL_PAD(LINE_USB_DP)) | (1U << PAL_PAD(LINE_USB_DM));
    uint16_t nBad = 0;
    for (uint8_t i = 0; i < NUM_DIG_INPUTS; i++)
    {
        if (!(mask & (1U << i)))
            continue;
        uint32_t nPad = PAL_PAD(digIn[i].GetLine());
        if (nOtherWake & (1U << nPad))
            nBad |= (1U << i);
        for (uint8_t j = 0; j < NUM_DIG_INPUTS; j++)
        {
            if ((j != i) && (mask & (1U << j)) && (PAL_PAD(digIn[j].GetLine()) == nPad))
                nBad |= (1U << i);
        }
    }
    return nBad;
}

// Warning on the config reply ID (base + CONFIG_TX_OFFSET, like every info message): type Warning 'R', src Config;
// data 0 = refused mask, data 1 = its inputs that cannot wake (bit i = input i), data 2 = the mask still in use
bool CheckWakeInputMask(uint32_t mask)
{
    uint16_t nBad = WakeInputMaskBadBits(mask);
    if (nBad == 0)
        return true;
    SendInfoMsg(MsgType::Warning, MsgSrc::Config, stConfig.stDevice.nBaseId, static_cast<uint16_t>(mask), nBad,
                stConfig.stDevice.nWakeInputMask);
    return false;
}
#endif

#if SLEEP_LOW_POWER
// custom-pdm (Dan s7a): lowest standby draw. Every PROFET to sleep / OFF mode (IN, DEN, DSEL low), MCP9808 alert
// output off and shutdown (0.1 uA typ instead of 200 uA, DS25095A Table 1-1). The status and error LEDs (PC1, PC0)
// are already switched off by States() (core/device.cpp) before EnterSleep. Nothing is restored here: the MCU
// resets on wake-up (EnterStopMode), and the normal start-up sets DEN high again (Profet constructor) and puts the
// MCP9808 back in continuous conversion (MCP9808::Init) before any current or temperature is read.
static void EnterLowPower()
{
    for (uint8_t i = 0; i < NUM_OUTPUTS; i++)
        pf[i].Sleep();

    // Result not needed: if it fails (I2C error, or a chip still locked by older firmware) the sensor stays on
    tempSensor.EnterShutdown();
}
#endif

#if SLEEP_LOW_POWER && WAKE_INPUT_PARAM
// custom-pdm (ADR-2026-12-24-sleep-input-hold). A digital input at battery level pushes (Vbat - 3.6 V) / 4.7k = 2.3 mA
// through its BAT54S into +3V3. A sleeping board uses about 1 mA and the regulator cannot sink current, so +3V3 would
// pass the STM32 limit of 4.0 V within about 10 ms (tools/verify_fault_states.py). So in sleep every input pin drives low
// and the current goes to ground through the pin (3 mA; DS10693 Table 14: 25 mA). A wake input stays an input, unless
// battery level is on it when the board falls asleep: then it is held low too, and checked at every RTC wake-up.
static uint32_t nHeldWakeInputs;

static void HoldInputLow(ioline_t line)
{
    palClearLine(line);
    palSetLineMode(line, PAL_MODE_OUTPUT_PUSHPULL);
}

static void ArmWakeInput(uint8_t i)
{
    const InputPull pull = stConfig.stDigInput[i].ePull;
    palSetLineMode(digIn[i].GetLine(), pull == InputPull::Up ? PAL_MODE_INPUT_PULLUP : pull == InputPull::Down ? PAL_MODE_INPUT_PULLDOWN : PAL_MODE_INPUT);
    EnableLineEventWithPull(digIn[i].GetLine(), pull);
}

// Battery level or just the input board's 10k pull-up to +3V3 (both read high)? Empty the input's 10 nF, let go against
// the internal pull-down and look 20 us later: 4.7k from the battery brings it over 3 V (9 V and up), 14.7k from +3V3
// only to 0.4 V.
static bool InputFedAboveRail(ioline_t line)
{
    HoldInputLow(line);
    chSysPolledDelayX(US2RTC(STM32_HCLK, 5));
    palSetLineMode(line, PAL_MODE_INPUT_PULLDOWN);
    chSysPolledDelayX(US2RTC(STM32_HCLK, 20));
    return palReadLine(line);
}

static void SleepInputs()
{
    const uint32_t nWake = stConfig.stDevice.bDisableDigInWake ? 0U : stConfig.stDevice.nWakeInputMask;
    nHeldWakeInputs = 0;
    for (uint8_t i = 0; i < NUM_DIG_INPUTS; i++)
    {
        const ioline_t line = digIn[i].GetLine();
        if ((nWake & (1U << i)) && !InputFedAboveRail(line))
        {
            ArmWakeInput(i);
            continue;
        }
        nHeldWakeInputs |= nWake & (1U << i);
        HoldInputLow(line);
    }
}

void SleepInputsRtc()
{
    for (uint8_t i = 0; i < NUM_DIG_INPUTS; i++)
    {
        if (!(nHeldWakeInputs & (1U << i)))
            continue;
        const ioline_t line = digIn[i].GetLine();
        // Same look as InputFedAboveRail (its 10 nF is empty: it was held low). 200 us was long enough for the 10k pull-up to
        // look like the battery: with that jumper fitted the switch stayed held low and never woke the board again
        palSetLineMode(line, PAL_MODE_INPUT_PULLDOWN);
        chSysPolledDelayX(US2RTC(16000000U, 20)); // STOP wakes on the 16 MHz HSI (RM0390 5.3.4)
        if (palReadLine(line))
        {
            HoldInputLow(line);
            continue;
        }
        nHeldWakeInputs &= ~(1U << i);
        ArmWakeInput(i);
        chSysPolledDelayX(US2RTC(16000000U, 3000)); // a pull-up charges the 10 nF first (50k: 2.5 ms): its edge is no switch
        EXTI_PENDING = 1U << PAL_PAD(line); // the pin's own mode changes can latch an edge
    }
}
#endif

#if SLEEP_LOW_POWER && WAKE_INPUT_PARAM
// custom-pdm: the wake inputs that read high now; a held one has battery level on it
static uint32_t WakeInputLevels()
{
    const uint32_t nWake = stConfig.stDevice.bDisableDigInWake ? 0U : stConfig.stDevice.nWakeInputMask;
    uint32_t nHigh = 0;
    for (uint8_t i = 0; i < NUM_DIG_INPUTS; i++)
    {
        if ((nWake & (1U << i)) && ((nHeldWakeInputs & (1U << i)) || palReadLine(digIn[i].GetLine())))
            nHigh |= 1U << i;
    }
    return nHigh;
}
#endif

void EnterSleep()
{
    #if SLEEP_LOW_POWER && WAKE_INPUT_PARAM
    nHeldWakeInputs = 0;
    const uint32_t nWakeBefore = WakeInputLevels();
    #endif

    // Clear CAN sleep request so we don't immediately re-enter sleep after waking up
    bSleepRequest = false;

    #if MCU_SAFETY
    SafetyBeforeSleep(); // custom-pdm: long watchdog timeout for the waits below and STOP
    #endif

    // Forced sleep can arrive with outputs on - shut them off, no current protection while stopped
    #if NUM_OUTPUTS > 0
    for (uint8_t i = 0; i < NUM_OUTPUTS; i++)
        pf[i].ForceOff();
    #endif

    #if SLEEP_LOW_POWER
    EnterLowPower(); // custom-pdm: after ForceOff (IN low): DEN / DSEL low, MCP9808 shutdown
    #endif

    // Stop transmitting before the transceiver goes to standby. A frame still
    // going out while another device on the bus falls asleep wakes it up again.
    // Frames already in the CAN mailboxes finish during the wait below.
    SetCanTxQuiet(true);
    chThdSleepMilliseconds(100);

    // Stop the CAN controller before its pins change. Left running, it sees the
    // RX pin taken away from it and answers with an error frame, and the error
    // flag the other nodes send back arrives just after the transceiver went to
    // standby - which wakes this device straight back up whenever anything else
    // is on the bus.
    StopCan();
    palSetLineMode(LINE_CAN_TX, PAL_MODE_OUTPUT_PUSHPULL);
    palSetLine(LINE_CAN_TX); // Recessive

    palSetLine(LINE_CAN_STANDBY); // CAN disabled

    // Let the transceiver settle in standby before any wake source is armed
    chThdSleepMilliseconds(20);

    // A PWM input's edge event would wake it, and the wake event below needs the same EXTI line
    for(uint8_t i = 0; i < NUM_DIG_INPUTS; i++)
        digIn[i].StopPwm();

    // Set wakeup sources

    // Digital inputs change detection, with configured pullup or pulldown
    // Can be disabled in config
    // custom-pdm (Dan B2): only the inputs in the wake-input mask (param 0x7F00 sub 5, default none) are armed, and
    // only while DisableDigInWake is off. WriteParam keeps shared-line pairs and the USB / CAN lines out of the mask
    // (CheckWakeInputMask above). Stock boards: every input, stock code.
    // Custom boards also hold every other input low, see SleepInputs above.
    #if SLEEP_LOW_POWER && WAKE_INPUT_PARAM
    SleepInputs();
    #else
    if(!stConfig.stDevice.bDisableDigInWake)
    {
        for(uint8_t i = 0; i < NUM_DIG_INPUTS; i++)
        {
            #if WAKE_INPUT_PARAM
            if (stConfig.stDevice.nWakeInputMask & (1U << i))
            #endif
                EnableLineEventWithPull(digIn[i].GetLine(), stConfig.stDigInput[i].ePull);
        }
    }
    #endif

    // CAN receive detection - can be disabled in config
    if(!stConfig.stDevice.bDisableCanWake)
    {
        palSetLineMode(LINE_CAN_RX, PAL_MODE_INPUT);
        palEnableLineEvent(LINE_CAN_RX, PAL_EVENT_MODE_BOTH_EDGES | PAL_STM32_PUPDR_FLOATING);
    }

    // USB detection - always active
    palSetLineMode(LINE_USB_DP, PAL_MODE_INPUT);
    palEnableLineEvent(LINE_USB_DP, PAL_EVENT_MODE_BOTH_EDGES | PAL_STM32_PUPDR_FLOATING);
    palSetLineMode(LINE_USB_DM, PAL_MODE_INPUT);
    palEnableLineEvent(LINE_USB_DM, PAL_EVENT_MODE_BOTH_EDGES | PAL_STM32_PUPDR_FLOATING);

    #if SLEEP_LOW_POWER && WAKE_INPUT_PARAM
    // custom-pdm: SleepInputs emptied the 10 nF of each wake input. With the input board's 10k pull-up it is high again 0.13 ms
    // later: an edge, which ended the sleep the moment it began, each time
    chThdSleepMilliseconds(2);
    #endif

    // Arming a line can latch an edge from the pin changing mode. Clear those so
    // only a real wake source ends the stop. One arriving from here on is still
    // pending at the WFI and wakes the MCU as it should.
    EXTI_PENDING = 0x0000FFFF;
    NVIC_ClearPendingIRQ(EXTI0_IRQn);
    NVIC_ClearPendingIRQ(EXTI1_IRQn);
    NVIC_ClearPendingIRQ(EXTI2_IRQn);
    NVIC_ClearPendingIRQ(EXTI3_IRQn);
    NVIC_ClearPendingIRQ(EXTI4_IRQn);
    NVIC_ClearPendingIRQ(EXTI9_5_IRQn);
    NVIC_ClearPendingIRQ(EXTI15_10_IRQn);

    #if SLEEP_LOW_POWER && WAKE_INPUT_PARAM
    // custom-pdm: a wake input that changed in the 0.12 s since the decision to sleep left no edge behind: the car would stay
    // dark with the key on. Waking is a reset anyway
    if (WakeInputLevels() != nWakeBefore)
        NVIC_SystemReset();
    #endif

    #if MCU_SAFETY
    SafetyEnterStop(); // custom-pdm: STOP with RTC wake-ups that refresh the watchdog (core/safety.h)
    #else
    EnterStopMode();
    #endif
}

#endif