#pragma once

#include <cstdint>
#include "port.h"
#include "custom_options.h"
#include "enums.h"
#include "pwm.h"

#if NUM_OUTPUTS > 0

extern float *pVarMap[VAR_MAP_SIZE];

struct Config_Output{
  bool bEnabled;
  uint16_t nInput;
  float fCurrentLimit;
  float fInrushLimit;
  uint16_t nInrushTime; //ms
  ProfetResetMode eResetMode;
  uint16_t nResetTime; //ms
  uint8_t nResetLimit;
  int8_t nPrimaryOutput;  //index of primary to follow, -1 = unpaired

  Config_PwmOutput stPwm;
};

#if PRO_FEATURES
// custom-pdm (docs/feature-parity.md P1 / P2): per-output protection extras, block 0x7D00 + output (core/param_defs.h)
struct Config_OutputExt{
  uint16_t nTripTime;       //ms above the current limit (after the inrush window) before a trip; 0 = trip on one sample
  uint16_t nMinCurrentTime; //ms below fMinCurrent while On before the undercurrent (open-load) flag sets
  float fMinCurrent;        //A; 0 = no undercurrent check
};

// IS reading at the top of the sense chain = "full scale": the PROFET fault current IIS(FAULT), 4.4 mA min (BTS7008-2EPA
// P_9.6.1.1, BTS70012-1ESP / BTS7004-1EPP P_9.6.4.1) x the 1.2 kOhm sense resistor = 5.3 V, or a load current above the
// measurable range. Either way it is a hard overcurrent: after the inrush window it trips at once, without the trip time
// (P1). It does not latch at once: a real inrush above the measurable range reads the same (docs/feature-parity.md "Found").
// The chain top is the PDZ3.3B zener ahead of the rail-to-rail TLV9004 follower (ADR-2026-11-20-is-buffer), not the ADC:
// at IIS(FAULT) min only about 0.4 mA reaches the zener (VZ 3.32 V min is specified at 5 mA, rdif up to 1 kOhm at
// 0.5 mA, -2.4 mV/K), so a fault may read about 2.7 V hot, not 3.3 V; the old 99 % (4054) could miss it. 75 % of the
// 12-bit range (3071 = 2.475 V at VDDA 3.3 V) sits under that and above every rated reading: BTS7008 11.2 A (rating 7.5 A),
// BTS7004 41 A (15 A), BTS70012 70 A (31 A) at the data-sheet kILIS (ADR-2026-11-20-kilis). Bench check: TBD.
#define PROFET_IS_FULL_SCALE 3071
#endif

//=============================================================================
// PWM read delay = timer count from PWM going high till ready to read ADC
//=============================================================================
// BTS7002-1EPP or BTS70012-1ESP
// Typical switch on time + current sense settle time = 130us + 5us = 135us, round up to 140us
// NOTE: Section 9.4 of the datasheet says this should be multiplied by 3x
// NOTE: Other datasheets do not say this, not using 3x
// ADC conversion = 20us
// Rise time = 20us
// 140us + 20us + 20us = 180us
// DSEL changeover takes max ~60us
#ifndef DSEL_SETTLE_US // custom-pdm: a board may set its own (custompdm_a port.h, presim)
#define DSEL_SETTLE_US 60
#endif

#define PWM_READ_DELAY_SINGLE_CH 180
// Min duty cycle @ 100Hz = 180us / 10ms  = 1.8%
// Min duty cycle @ 200Hz = 180us / 5ms   = 3.6%
// Min duty cycle @ 400Hz = 180us / 2.5ms = 7.2%

// BTS7008-2EPA
// Typical switch on time + current sense settle time = 60us + 5us = 65us, round up to 70us
// ADC conversion = 20us
// Rise time = 20us
// 70us + 20us + 20us = 110us
#define PWM_READ_DELAY_DOUBLE_CH 110
// Min duty cycle @ 100Hz = 110us / 10ms  = 1.1%
// Min duty cycle @ 200Hz = 110us / 5ms   = 2.2%
// Min duty cycle @ 400Hz = 110us / 2.5ms = 4.4%
//=============================================================================

class Profet
{
public:
#ifndef BTS7004_1EPP_KILIS
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wswitch"
#endif
    Profet( int num, ProfetModel model, ioline_t inLine, ioline_t den, ioline_t dsel, AnalogChannel ain, 
            PWMDriver *pwmDriver, const PWMConfig *pwmCfg, PwmChannel pwmCh)
        :   m_num(num), m_model(model), m_in(inLine), m_den(den), m_dsel(dsel), m_ain(ain), 
            m_pwmDriver(pwmDriver), m_pwmCfg(pwmCfg), m_pwmChannel(pwmCh),
            pwm(pwmDriver, pwmCfg, pwmCh)
    {
        // Always on
        palSetLine(m_den);

        switch (model)
        {
        case ProfetModel::BTS7002_1EPP:
        #ifdef BTS7002_1EPP_KILIS
            fKILIS = BTS7002_1EPP_KILIS;
        #endif
            nPwmReadDelay = PWM_READ_DELAY_SINGLE_CH;
            break;
        case ProfetModel::BTS7008_2EPA_CH1:
        case ProfetModel::BTS7008_2EPA_CH2:
        #ifdef BTS7008_2EPA_KILIS
            fKILIS = BTS7008_2EPA_KILIS;
        #endif
            nPwmReadDelay = PWM_READ_DELAY_DOUBLE_CH;
            break;
        case ProfetModel::BTS70012_1ESP:
        #ifdef BTS70012_1ESP_KILIS
            fKILIS = BTS70012_1ESP_KILIS;
        #endif
            nPwmReadDelay = PWM_READ_DELAY_SINGLE_CH;
            break;
#ifdef BTS7004_1EPP_KILIS
        case ProfetModel::BTS7004_1EPP:
            fKILIS = BTS7004_1EPP_KILIS;
            nPwmReadDelay = PWM_READ_DELAY_SINGLE_CH;
            break;
#endif
        }
    }
#ifndef BTS7004_1EPP_KILIS
    // custom-pdm: no case for BTS7004_1EPP on boards without it (an empty case changes the stock code), so the
    // -Wswitch warning is silenced for these two switches only (see profet.cpp CalculateCurrent)
#pragma GCC diagnostic pop
#endif

    static const uint16_t nBaseIndex = 0x1000;

    void SetConfig(Config_Output *config)
    {
        pConfig = config;
        pInput = pVarMap[config->nInput];

        pwm.SetConfig(&config->stPwm);
    }

    void Update(bool bOutEnabled);
#if PRO_FEATURES
    // custom-pdm (P1 / P2): the output's extra protection settings (stConfig.stOutputExt[i])
    void SetConfigExt(Config_OutputExt *ext) { pExt = ext; }
    // custom-pdm (P3): master retry. Overcurrent or Fault -> Off; the Off state clears the trip count (stock Update)
    // and the output then follows its input again, from a new inrush window (a load that is still shorted trips again).
    void MasterRetry()
    {
        if (eState == ProfetState::Overcurrent || eState == ProfetState::Fault)
            eState = ProfetState::Off;
    }
    // custom-pdm: the PC tool's output test. On for nMs as if switched on and enabled, whatever the settings say; every limit,
    // the heat cut-off and the starter block still hold. It ends here, not in the PC: with the cable out or the PC dead
    // the output goes back to its own settings all the same. 0 = stop.
    static constexpr uint16_t TEST_MAX_MS = 10000;
    void Test(uint16_t nMs)
    {
        nTestMs = 0; // DeviceThread must not see the new time with the old start
        nTestStart = SYS_TIME;
        nTestMs = nMs;
    }
    float fUndercurrent = 0; // custom-pdm (P2): var map, 1 = On and below the minimum current for the set time
#endif
#if SLEEP_LOW_POWER
    // custom-pdm: IN, DEN (and DSEL on dual parts) low just before STOP mode, so the PROFET goes to sleep / OFF mode
    void Sleep();
#endif

    // Dual-channel devices share one IS pin, DSEL picks which channel it reports.
    // Outputs are updated in two passes so DSEL only settles twice per cycle:
    // pass 0 = single-channel and CH1, pass 1 = CH2
    uint8_t GetDselPass() const { return (m_model == ProfetModel::BTS7008_2EPA_CH2) ? 1 : 0; }
    bool IsDualChannel() const
    {
        return (m_model == ProfetModel::BTS7008_2EPA_CH1) || (m_model == ProfetModel::BTS7008_2EPA_CH2);
    }
    void SelectDsel();

    // Immediately de-energize the output, used before entering a fatal error
    void ForceOff()
    {
        pwm.Off();
        palClearLine(m_in);
        eState = ProfetState::Off;
        fOutput = 0;
    }

    float GetCurrent() { return *const_cast<volatile float*>(&fCurrent); }
    ProfetState GetState() { return eState; }
    uint16_t GetOcCount() { return nOcCount; }
    uint8_t GetDutyCycle()
    {
        if (eState == ProfetState::On)
            return pwm.GetDutyCycle();

        return 0;
    };

    Profet *pPrimary = nullptr;   // non-null if this output is a follower
    Profet *pFollower = nullptr;  // non-null if this output is a primary with a follower

    bool IsPwmEnabled() { return pwm.IsEnabled(); }
    uint16_t GetFrequency() { return pConfig->stPwm.nFreq; }

    float fOutput;
    float fCurrent;
    float fOvercurrent;
    float fFault;

private:
    const uint16_t m_num;
    const ProfetModel m_model;
    const ioline_t m_in;
    const ioline_t m_den;
    const ioline_t m_dsel;
    const AnalogChannel m_ain;
    PWMDriver *m_pwmDriver;
    const PWMConfig *m_pwmCfg;
    const PwmChannel m_pwmChannel;

    Config_Output *pConfig;

    float *pInput;

    // eState/nOcCount are written by DeviceThread's Update() and read by
    // CanCyclicTxThread via GetState()/GetOcCount() - volatile so the reader
    // thread can't have the value cached/hoisted by the compiler.
    volatile ProfetState eState;
    ProfetState eReqState;
    ProfetState eLastState;

    uint16_t nIS;         // Raw analog current value
    uint16_t nLastIS = 0; // Last analog current value
    float fKILIS;         // Current scaling factor

    bool bInRushActive;
    uint32_t nInRushOnTime;

    volatile uint16_t nOcCount;       // Number of overcurrents
    uint32_t nOcTriggerTime; // Time of overcurrent

    Pwm pwm;
    uint16_t nPwmReadDelay = 0;

    void FollowerUpdate();
    void MeasureCurrent();
    void CalculateCurrent();

#if PRO_FEATURES
    // custom-pdm (P1 / P2)
    Config_OutputExt *pExt = nullptr;
    // Under PWM the current is read only inside a window of the pulse, else the last reading stays. At every switch-on the
    // one from before goes: after a short it was the short-circuit current, and each retry tripped on it, repaired or not.
    void ForgetCurrent() { nIS = nLastIS = 0; bPwmRead = false; nOverLast = SYS_TIME; }
    volatile uint16_t nTestMs = 0;
    volatile uint32_t nTestStart = 0;
    bool InTest()
    {
        if (nTestMs != 0 && (uint32_t)(SYS_TIME - nTestStart) >= nTestMs)
            nTestMs = 0;
        return nTestMs != 0;
    }
    bool bPwmRead = false;        // read at least once since switch-on
    bool bOverLimit = false;      // above the current limit since nOverLimitStart
    uint32_t nOverLimitStart = 0;
    bool bUnderLimit = false;     // On and below the minimum current at the last check
    uint32_t nUnderTime = 0;      // ms below the minimum, added up over a flasher's on phases
    uint32_t nUnderLast = 0;      // last check below the minimum
    uint32_t nOverSum = 0;        // ms over the limit, inrush included, added up over a flasher's on phases
    uint32_t nOverSeen = 0;       // last check over the limit
    uint32_t nOverLast = 0;       // last check while On
    bool TripTimeExpired(bool bFull);
    bool OverForGood(bool bOver, bool bCurrent);
    void UpdateUndercurrent();
#endif
};
#endif