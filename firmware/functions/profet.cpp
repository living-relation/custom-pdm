#include "profet.h"
#include "dbc.h"

#if NUM_OUTPUTS > 0
void Profet::Update(bool bOutEnabled)
{
    eLastState = eState;

#if PRO_FEATURES
    const bool bTest = InTest(); // custom-pdm: output test of the PC tool
    if (!pConfig->bEnabled && !bTest)
#else
    if (!pConfig->bEnabled)
#endif
    {
        pwm.Off();
        palClearLine(m_in);
        nOcCount = 0;
        eState = ProfetState::Off;
        fCurrent = 0;
        fOutput = 0;
#if PRO_FEATURES
        bOverLimit = false; // custom-pdm (P1 / P2)
        ForgetCurrent(); // the first output of a pair looks at the second one's reading too
        fOvercurrent = 0; // stock leaves both as they were: a warning lamp on them stayed on
        fFault = 0;
        UpdateUndercurrent();
#endif
        return;
    }

    // DSEL for dual-channel devices is set by the caller, see SelectDsel()

    // Follower device — mirror primary
    if (pPrimary != nullptr)
    {
        FollowerUpdate();
        return;
    }

#if PRO_FEATURES
    if ((*pInput || bTest) && bOutEnabled)
#else
    if ((*pInput) && bOutEnabled)
#endif
        eReqState = ProfetState::On;
    else
        eReqState = ProfetState::Off;

    MeasureCurrent();

    // Sum follower current into primary's reported current
#if PRO_FEATURES
    const float fOwn = fCurrent;
#endif
    if (pFollower != nullptr && pFollower->eState != ProfetState::Fault)
        fCurrent += pFollower->fCurrent;

#if PRO_FEATURES
    // custom-pdm: a pair shares its limit. When one wire comes off, the other chip alone may carry two thirds of it (1.33 times
    // its rating, under what the board stands); above that the pair is over its limit. A normal uneven share (60 / 40) never is.
    float fTrip = fCurrent;
    if (pFollower != nullptr)
    {
        const float fMost = fOwn > pFollower->fCurrent ? fOwn : pFollower->fCurrent;
        if (fMost * 1.5f > fTrip)
            fTrip = fMost * 1.5f;
    }
    // custom-pdm: a reading at the top of its range is over any limit. The setting goes to 100 A, more than can be measured: with
    // such a limit a short was never cut
    const bool bFull = nIS >= PROFET_IS_FULL_SCALE || (pFollower != nullptr && pFollower->nIS >= PROFET_IS_FULL_SCALE);
    const bool bOver = bFull || fTrip > pConfig->fCurrentLimit;
#else
    #define fTrip fCurrent // stock code, unchanged
#endif

    // Check for fault (device overcurrent/overtemp/short)
    // Raw ADC current reading will be very high
    if (nIS > 30000)
    {
        eState = ProfetState::Fault;
    }

    // Follower hardware fault is permanent — bring down the primary too
    if (pFollower != nullptr && pFollower->eState == ProfetState::Fault)
        eState = ProfetState::Fault;

    bInRushActive = (SYS_TIME - nInRushOnTime) < pConfig->nInrushTime;

    switch (eState)
    {
    case ProfetState::Off:
        pwm.Off();

        palClearLine(m_in);

        nOcCount = 0;

        // Check for turn on
        if (eReqState == ProfetState::On)
        {
            nInRushOnTime = SYS_TIME;
            eState = ProfetState::On;
#if PRO_FEATURES
            ForgetCurrent();
#endif
        }
        break;

    case ProfetState::On:
#if PWM_FREQ_INPUT
        // custom-pdm: variable frequency below its minimum (engine stopped): channel off, IN held low. Duty 0 alone
        // would leave IN high if the duty changed mid-period on a timer without compare preload.
        if (pwm.IsEnabled() && pwm.IsFreqOff())
        {
            pwm.Off();
            palClearLine(m_in);
        }
        else
#endif
        if (pwm.IsEnabled())
            pwm.On();
        else
#if PRO_FEATURES
        {
            // custom-pdm: PWM switched off in the settings while the output is on. Stock left the timer running: it pulled
            // the output low once per period until the next switch-off
            if (pwm.IsRunning())
                pwm.Off();
            palSetLine(m_in);
        }
#else
            palSetLine(m_in);
#endif

        // Check for turn off
        if (eReqState == ProfetState::Off)
        {
            eState = ProfetState::Off;
        }

#if PRO_FEATURES
        // custom-pdm (P1): the trip-time clock runs only while above the current limit after the inrush window
        if (!bOver || bInRushActive)
            bOverLimit = false;
#endif

        // Overcurrent
#if PRO_FEATURES
        if (bOver && !bInRushActive && TripTimeExpired(bFull)) // custom-pdm (P1)
#else
        if (fTrip > pConfig->fCurrentLimit && !bInRushActive)
#endif
        {
            nOcTriggerTime = SYS_TIME;
            nOcCount++;
            eState = ProfetState::Overcurrent;
        }

#if PRO_FEATURES
        else if (OverForGood(bOver, fTrip > 0)) // custom-pdm: a flasher whose flashes end before the trip time does
        {
            nOcTriggerTime = SYS_TIME;
            nOcCount++;
            eState = ProfetState::Overcurrent;
        }
#endif

        // Inrush overcurrent
        if (fCurrent > pConfig->fInrushLimit && bInRushActive)
        {
            nOcTriggerTime = SYS_TIME;
            nOcCount++;
            eState = ProfetState::Overcurrent;
        }

        break;

    case ProfetState::Overcurrent:
        pwm.Off();

        palClearLine(m_in);

        // No reset, or overcurrent count exceeded - latch fault
        // Checked first so nothing below can override it
        if ((pConfig->eResetMode == ProfetResetMode::None) ||
            (pConfig->eResetMode == ProfetResetMode::Count && nOcCount >= pConfig->nResetLimit))
        {
            eState = ProfetState::Fault;
        }
        // Check for turn off
        else if (eReqState == ProfetState::Off)
        {
            eState = ProfetState::Off;
        }
        // Overcurrent reset time exceeded
        // ResetEndless or ResetCount
        else if ((SYS_TIME - nOcTriggerTime) > pConfig->nResetTime)
        {
            nInRushOnTime = SYS_TIME;
            eState = ProfetState::On;
#if PRO_FEATURES
            ForgetCurrent();
#endif
        }
        break;

    case ProfetState::Fault:
        pwm.Off();

        palClearLine(m_in);
        // Fault requires power cycle, no way out
        break;
    }

    pwm.Update();

    // Set var map values
    fOutput = eState == ProfetState::On ? 1 : 0;
    fOvercurrent = eState == ProfetState::Overcurrent ? 1 : 0;
    fFault = eState == ProfetState::Fault ? 1 : 0;

#if PRO_FEATURES
    // custom-pdm (P1 / P2)
    if (eState != ProfetState::On)
        bOverLimit = false;
    UpdateUndercurrent();
#endif

#ifdef LINE_E2
    palClearLine(LINE_E2);
#endif
}

#if PRO_FEATURES
// custom-pdm (P1, docs/feature-parity.md): called while above the current limit after the inrush window. True = trip
// now: trip time 0 (stock behaviour, one sample), above the inrush limit or IS at the ADC full scale (hard
// overcurrent / PROFET fault signal, PROFET_IS_FULL_SCALE), or above the limit for the whole trip time.
bool Profet::TripTimeExpired(bool bFull)
{
    if (pExt == nullptr || pExt->nTripTime == 0)
        return true;

    if (fCurrent > pConfig->fInrushLimit || bFull)
        return true;

    if (!bOverLimit)
    {
        bOverLimit = true;
        nOverLimitStart = SYS_TIME;
    }

    return (uint32_t)(SYS_TIME - nOverLimitStart) >= pExt->nTripTime;
}

// custom-pdm: called each pass while On. A flasher starts the inrush window and the trip time again at every flash; with flashes
// shorter than the two an overload, or a dead short, was never cut. So the time over the limit, inrush included, also adds up
// from one switch-on to the next: three times what one switch-on may have = cut. Time at a healthy current takes off four times
// its length (a good lamp is back at 0 in the same flash), a second without an overload takes off all.
bool Profet::OverForGood(bool bOver, bool bCurrent)
{
    const uint32_t nNow = SYS_TIME;
    const uint32_t nStep = nNow - nOverLast; // ForgetCurrent sets it at switch-on
    nOverLast = nNow;

    if ((uint32_t)(nNow - nOverSeen) >= 1000)
        nOverSum = 0;

    if (bOver)
    {
        nOverSum += nStep;
        nOverSeen = nNow;
    }
    else if (bCurrent)
        nOverSum -= (nOverSum < 4 * nStep) ? nOverSum : 4 * nStep;

    const uint32_t nOnce = pConfig->nInrushTime + (pExt != nullptr ? pExt->nTripTime : 0);
    if (!bOver || nOverSum <= 3 * nOnce)
        return false;
    nOverSum = 0;
    return true;
}

// custom-pdm (P2, ECUMaster PMU "Min current" -> UNDERCURRENT): while the output is On (and its PWM duty is not 0),
// a current below fMinCurrent for nMinCurrentTime sets fUndercurrent; the output keeps running. The flag clears at
// once when the current is back at or above the minimum, when the output trips, or after it was off for UNDER_HOLD_MS.
// Time below the minimum adds up over the on phases of a flasher (350 ms on / off): a count that starts again at every
// flash never reached 500 ms, so a blown turn-signal bulb was never flagged.
void Profet::UpdateUndercurrent()
{
    static constexpr uint32_t UNDER_HOLD_MS = 1000;
    const uint32_t nNow = SYS_TIME;
    const bool bLimit = (pExt != nullptr) && (pExt->fMinCurrent > 0);
    const bool bDriven = (eState == ProfetState::On) && !(pwm.IsEnabled() && pwm.GetDutyCycle() == 0);

    // PWM pulse too short to measure, or not measured yet since switch-on: nothing is known about the load
    if (bLimit && bDriven && pwm.IsEnabled() && !bPwmRead)
        return;

    if (bLimit && bDriven && fCurrent < pExt->fMinCurrent)
    {
        if (bUnderLimit)
            nUnderTime += nNow - nUnderLast;
        bUnderLimit = true;
        nUnderLast = nNow;
        if (nUnderTime >= pExt->nMinCurrentTime)
            fUndercurrent = 1;
        return;
    }

    bUnderLimit = false;
    const bool bOffPhase = bLimit && !bDriven && (eState == ProfetState::Off || eState == ProfetState::On);
    if (!bOffPhase || (uint32_t)(nNow - nUnderLast) >= UNDER_HOLD_MS)
    {
        nUnderTime = 0;
        fUndercurrent = 0;
    }
}
#endif

void Profet::FollowerUpdate()
{
    MeasureCurrent();

#if PRO_FEATURES
    // custom-pdm: a fault taken over from the first output goes with it (switched off and on in the settings). Stock kept it
    // here, and it put the first output back in fault at once
    if (eState == ProfetState::Fault && pPrimary->eState == ProfetState::Off)
        eState = ProfetState::Off;
#endif

    // Hardware fault — independent, permanent
    if (nIS > 30000)
        eState = ProfetState::Fault;

    if (eState == ProfetState::Fault)
    {
        pwm.Off();
        palClearLine(m_in);
        fOutput = 0; 
        fOvercurrent = 0; 
        fFault = 1;
        return;
    }

    // Mirror primary state
    if (pPrimary->eState == ProfetState::On)
    {
#if PRO_FEATURES
        if (eLastState != ProfetState::On)
            ForgetCurrent();
#endif
#if PWM_FREQ_INPUT
        if (pPrimary->IsPwmEnabled() && pPrimary->pwm.IsFreqOff())
        {
            // custom-pdm: primary's variable frequency below its minimum: no pulses on the follower either
            pwm.Off();
            palClearLine(m_in);
        }
        else
#endif
        if (pPrimary->IsPwmEnabled())
        {
            pwm.EnsureStarted();
#if PWM_FREQ_INPUT
            // custom-pdm: copy the primary's timer period, so a variable (tach) frequency is followed too
            pwm.OverridePeriod(pPrimary->pwm.GetPeriod());
#else
            pwm.OverrideFrequency(pPrimary->GetFrequency());
#endif
            pwm.SetDutyCycle(pPrimary->GetDutyCycle());
            // Align follower timer phase to primary on first enable so both switches
            // transition simultaneously. Both timers share the same APB clock so
            // there is no ongoing drift — only the initial phase offset needs fixing.
            if (eLastState != ProfetState::On
#if PRO_FEATURES
                || !(m_pwmDriver->enabled & (1U << static_cast<uint8_t>(m_pwmChannel))) // custom-pdm: PWM set while the pair is on
#endif
               )
                m_pwmDriver->tim->CNT = pPrimary->m_pwmDriver->tim->CNT;
            pwm.On();
        }
        else
        {
            pwm.Off();
            palSetLine(m_in);
        }
        eState = ProfetState::On;
    }
    else
    {
        pwm.Off();
        palClearLine(m_in);
        eState = pPrimary->eState;
    }

    fOutput = eState == ProfetState::On ? 1 : 0;
    fOvercurrent = eState == ProfetState::Overcurrent ? 1 : 0;
    fFault = 0;
}

#if SLEEP_LOW_POWER
void Profet::Sleep()
{
    // Infineon PROFET+2 12V data sheets: with IN low and DEN high the part draws IGND(STBY) / IGND(OFF_D)
    // 1.2 mA typ, 1.8 mA max (BTS7008-2EPA Table 10 P_6.5.1.5, BTS70012-1ESP P_6.5.25.5, BTS7004-1EPP P_6.5.21.5);
    // with IN and DEN low (BTS7008-2EPA: DSEL low too, section 6.1.3) it is in sleep / OFF mode, under 2.2 uA.
    // IN is already low: EnterSleep calls the upstream ForceOff() (PWM off, IN low) first; this adds DEN / DSEL.
    // No current is read after this: the MCU stops and resets on wake-up (constructor sets DEN high again).
    palClearLine(m_den);
    if (m_model == ProfetModel::BTS7008_2EPA_CH1 || m_model == ProfetModel::BTS7008_2EPA_CH2)
        palClearLine(m_dsel);
}
#endif

void Profet::SelectDsel()
{
    // Select the IS channel on dual-channel devices
    // Caller waits DSEL_SETTLE_US before measuring, once for all outputs in the pass
    if (m_model == ProfetModel::BTS7008_2EPA_CH1)
        palClearLine(m_dsel);
    else if (m_model == ProfetModel::BTS7008_2EPA_CH2)
        palSetLine(m_dsel);
}

void Profet::MeasureCurrent()
{
#if PRO_FEATURES
    // custom-pdm: the second output of a pair runs the first one's PWM with its own PWM setting off. Read at any moment, its
    // current was 0 in every pause, so a pair over its limit under PWM was never cut
    // And only the first one's counts: with PWM left on in the second one's own settings, the current of a pair without PWM was never read
    if ((pPrimary != nullptr ? pPrimary->IsPwmEnabled() && m_pwmDriver->state == PWM_READY : pwm.IsEnabled()) && eState == ProfetState::On)
#else
    if (pwm.IsEnabled() && eState == ProfetState::On)
#endif
    {
        // Assign to local vars to prevent CNT rolling over and slipping past check
        // Example:
        // CCR = 2500
        // When checking read delay CNT = 2499
        // Before getting to the CNT < CCR check the CNT has rolled over to 0
        // This will cause an incorrect reading
        // Copying to local var freezes the CNT value
        uint32_t nCCR = m_pwmDriver->tim->CCR[static_cast<uint8_t>(m_pwmChannel)];
        uint32_t nCNT = m_pwmDriver->tim->CNT;

        // Delay for the first 1/3 of the PWM period to allow current to stabilize after switching, or a fixed min delay if the period is very short. 
        // This ensures we don't read during the switching transient
        uint32_t nDelay = (nCCR / 3 > nPwmReadDelay) ? nCCR / 3 : nPwmReadDelay;

        if ((nCCR > nDelay) &&
            (nCNT > nDelay) &&
            (nCNT < nCCR))
        {
            //==============================================================================
            //Trigger E2 on channel 1 for debug purposes to verify timing
#ifdef LINE_E2
            if (m_num == 1)
                palSetLine(LINE_E2);
#endif
            //==============================================================================

            nIS = GetAdcRaw(m_ain);
            nLastIS = nIS;
#if PRO_FEATURES
            bPwmRead = true;
#endif
        }
        else
        {
            nIS = nLastIS;
        }
    }
    else
        nIS = GetAdcRaw(m_ain);

    CalculateCurrent();
}

#ifndef BTS7004_1EPP_KILIS
// custom-pdm: see the Profet constructor (profet.h): no BTS7004_1EPP case on boards without it
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wswitch"
#endif
void Profet::CalculateCurrent()
{
    // Current = (rawVal * (VDDA / 4095)) / 1.2k) * kILIS
    fCurrent = (((float)nIS * (GetVDDA() / 4095)) / 1200) * fKILIS;

    // Noise floor — ignore current below measurable threshold
    switch (m_model)
    {
    case ProfetModel::BTS7002_1EPP:
        if (fCurrent <= 0.5f)
            fCurrent = 0;
        break;
    case ProfetModel::BTS7008_2EPA_CH1:
    case ProfetModel::BTS7008_2EPA_CH2:
        if (fCurrent <= 0.2f)
            fCurrent = 0;
        break;
    case ProfetModel::BTS70012_1ESP:
        if (fCurrent <= 1.0f)
            fCurrent = 0;
        break;
#ifdef BTS7004_1EPP_KILIS
    case ProfetModel::BTS7004_1EPP:
        // custom-pdm: same floor as BTS7002-1EPP (similar kILIS). Not measured. Only on boards that fit it
        // (custompdm_b), so stock builds keep the stock switch.
        if (fCurrent <= 0.5f)
            fCurrent = 0;
        break;
#endif
    }
}
#ifndef BTS7004_1EPP_KILIS
#pragma GCC diagnostic pop
#endif

#endif
