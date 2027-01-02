#include "keypad.h"
#include "can_frame.h"
#include "blink_keypad.h"
#include "grayhill_keypad.h"

static THD_WORKING_AREA(waKeypadThread, 512);

static void KeypadThread(void *arg)
{
    Keypad *keypads = static_cast<Keypad *>(arg);

    chRegSetThreadName("Keypad");

    // Send start messages for all enabled keypads
    for (uint8_t k = 0; k < NUM_KEYPADS; k++)
    {
        if (!keypads[k].IsEnabled())
            continue;
        CANTxFrame msg = keypads[k].GetStartMsg();
        PostTxFrame(&msg, KeypadBus(*keypads[k].pConfig));
        chThdSleepMilliseconds(KEYPAD_TX_MSG_SPLIT);
    }

    while (1)
    {
        for (uint8_t k = 0; k < NUM_KEYPADS; k++)
        {
            if (!keypads[k].IsEnabled())
                continue;

            if (!keypads[k].bStartMsgSent) {
                CANTxFrame startMsg = keypads[k].GetStartMsg();
                #if PRO_FEATURES
                if (startMsg.DLC != 0) // custom-pdm: the start message has CAN ID 0 (CANopen NMT), so the check below never let it out
                #else
                if (CanId(startMsg) != 0) 
                #endif
                    PostTxFrame(&startMsg, KeypadBus(*keypads[k].pConfig));
                keypads[k].bStartMsgSent = true;
                chThdSleepMilliseconds(KEYPAD_TX_MSG_SPLIT);
            }

            for (uint8_t i = 0; i < keypads[k].GetNumTxMsgs(); i++)
            {
                CANTxFrame msg = keypads[k].GetTxMsg(i);
                if (CanId(msg) != 0)
                    PostTxFrame(&msg, KeypadBus(*keypads[k].pConfig));
                chThdSleepMilliseconds(KEYPAD_TX_MSG_SPLIT);
            }
        }

        chThdSleepMilliseconds(KEYPAD_TX_MSG_DELAY);
    }
}

msg_t Keypad::InitThread(Keypad *keypads)
{
    chThdCreateStatic(waKeypadThread, sizeof(waKeypadThread), NORMALPRIO, KeypadThread, keypads);
    return MSG_OK;
}

void Keypad::SetConfig(Config_Keypad* config)
{
    pConfig = config;
    pDimmingInput = pVarMap[config->nDimmingVar];

    if (config->eModel < KeypadModel::Grayhill6Key) {
        fnCheckMsg = CheckMsgBlinkMarine;
        fnGetTxMsg = GetTxMsgBlinkMarine;
        fnGetStartMsg = GetStartMsgBlinkMarine;
        fnSetModel = SetModelBlinkMarine;
        nNumTxMsgs = 4;
    } else {
        fnCheckMsg = CheckMsgGrayhill;
        fnGetTxMsg = GetTxMsgGrayhill;
        fnGetStartMsg = GetStartMsgGrayhill;
        fnSetModel = SetModelGrayhill;
        nNumTxMsgs = 2;
    }

    fnSetModel(this);
}

void Keypad::Update()
{
    CheckTimeout();

    #if PRO_FEATURES // custom-pdm: a keypad, key or dial switched off in the settings while on stayed on, and the output it drives with it
    for (uint8_t i = 0; i < KEYPAD_MAX_BUTTONS; i++)
        if (!pConfig->bEnabled || i >= nNumButtons || !button[i].pConfig->bEnabled)
        {
            fButtonVal[i] = 0;
            button[i].input.Release();
        }
    for (uint8_t i = 0; i < KEYPAD_MAX_DIALS; i++)
        if (!pConfig->bEnabled || i >= nNumDials || !pConfig->stDial[i].bEnabled)
            fDialVal[i] = 0;
    for (uint8_t i = 0; i < KEYPAD_MAX_ANALOG_INPUTS; i++)
        if (!pConfig->bEnabled || i >= numAnalogInputs)
            fAnalogVal[i] = 0;
    #endif

    for (uint8_t i = 0; i < nNumButtons; i++)
        button[i].UpdateLedState();
}

void Keypad::CheckTimeout()
{
    if (!pConfig->bEnabled)
        return;

    if (!pConfig->bTimeoutEnabled)
        return;

    if (SYS_TIME - nLastRxTime > pConfig->nTimeout)
    {
        // Timeout - reset values
        for (uint8_t i = 0; i < KEYPAD_MAX_BUTTONS; i++)
            fButtonVal[i] = 0;
        for (uint8_t i = 0; i < KEYPAD_MAX_DIALS; i++)
            fDialVal[i] = 0;
        for (uint8_t i = 0; i < KEYPAD_MAX_ANALOG_INPUTS; i++)
            fAnalogVal[i] = 0;
    }
}

bool Keypad::CheckMsg(CANRxFrame frame, uint8_t nBus)
{
    if (!pConfig->bEnabled || !fnCheckMsg || KeypadBus(*pConfig) != nBus)
        return false;
    #if PRO_FEATURES
    // custom-pdm: boot-up message (CANopen, 700h + node ID, one byte 0). The keypad just got its power, later than this board or
    // again, and as shipped it stays silent until it is started: the thread sends the start message again. Whatever was held
    // down is let go (buttons are sent on a change only, so the release would be lost); latched buttons keep their state.
    if (CanIsExt(frame) || frame.DLC == 0) // a 29-bit message with the same number, or an empty one, is not the keypad's
        return false;
    if (CanId(frame) == KEYPAD_BOOT_ID + pConfig->nNodeId && frame.data8[0] != 0)
    {
        nLastRxTime = SYS_TIME; // heartbeat (keys are sent on a change only): it is there
        return true;
    }
    if (CanId(frame) == KEYPAD_BOOT_ID + pConfig->nNodeId && frame.DLC == 1)
    {
        for (uint8_t i = 0; i < nNumButtons; i++)
            fButtonVal[i] = button[i].UpdateState(false);
        for (uint8_t i = 0; i < KEYPAD_MAX_DIALS; i++)
        {
            dial[i].Reset(); // its counts start at 0 again
            fDialVal[i] = 0;
        }
        nLastRxTime = SYS_TIME;
        bStartMsgSent = false;
        return true;
    }
    #endif
    return fnCheckMsg(this, frame);
}

CANTxFrame Keypad::GetTxMsg(uint8_t nIndex)
{
    if (!pConfig->bEnabled || !fnGetTxMsg)
        return {};

    if (pConfig->eModel != eLastModel) {
        fnSetModel(this);
        eLastModel = pConfig->eModel;
    }

    return fnGetTxMsg(this, nIndex);
}

CANTxFrame Keypad::GetStartMsg()
{
    if (!fnGetStartMsg)
        return {};
    return fnGetStartMsg(this);
}
