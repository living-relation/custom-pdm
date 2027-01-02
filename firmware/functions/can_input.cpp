#include "can_input.h"
#include "dbc.h"
#include "can_frame.h"

bool CanInput::CheckMsg(const CANRxFrame &rx, uint8_t nBus)
{
    if (!pConfig->bEnabled)
        return false;
    if (CanInputBus(*pConfig) != nBus)
        return false;
    if ((CanIsExt(rx) != (pConfig->nIDE == 1)) ||
        (pConfig->nID != CanId(rx)))
        return false;
    if (pConfig->nBitLength == 0)
        return false;

    #if PRO_FEATURES
    // custom-pdm: a message too short to hold this signal does not carry it. The chip leaves the missing bytes as an earlier
    // message left them, so stock read another message's number here. The time-out goes on as if nothing came.
    if (Dbc::BytesNeeded(pConfig->nStartBit, pConfig->nBitLength, pConfig->eByteOrder) > rx.DLC)
        return false;
    #endif

    nLastRxTime = SYS_TIME;

    fVal = Dbc::DecodeFloat(rx.data8, pConfig->nStartBit, pConfig->nBitLength,
                            pConfig->fFactor, pConfig->fOffset,
                            pConfig->eByteOrder, pConfig->bSigned);

    // Use Input to enable momentary/latching
    switch (pConfig->eOperator)
    {
    case Operator::Equal:
        fOutput = input.Check(pConfig->eMode, false, fVal == pConfig->fOperand);
        break;

    case Operator::NotEqual:
        fOutput = input.Check(pConfig->eMode, false, fVal != pConfig->fOperand);
        break;

    case Operator::GreaterThan:
        fOutput = input.Check(pConfig->eMode, false, fVal > pConfig->fOperand);
        break;

    case Operator::LessThan:
        fOutput = input.Check(pConfig->eMode, false, fVal < pConfig->fOperand);
        break;

    case Operator::GreaterThanOrEqual:
        fOutput = input.Check(pConfig->eMode, false, fVal >= pConfig->fOperand);
        break;

    case Operator::LessThanOrEqual:
        fOutput = input.Check(pConfig->eMode, false, fVal <= pConfig->fOperand);
        break;

    case Operator::BitwiseAnd:
        #if PRO_FEATURES
        fOutput = input.Check(pConfig->eMode, false, (Dbc::MaskBits(fVal) & Dbc::MaskBits(pConfig->fOperand)) != 0); // custom-pdm
        #else
        fOutput = input.Check(pConfig->eMode, false, ((uint32_t)fVal & (uint32_t)pConfig->fOperand) > 0);
        #endif
        break;

    case Operator::BitwiseNand:
        #if PRO_FEATURES
        fOutput = input.Check(pConfig->eMode, false, (Dbc::MaskBits(fVal) & Dbc::MaskBits(pConfig->fOperand)) == 0); // custom-pdm
        #else
        fOutput = input.Check(pConfig->eMode, false, !(((uint32_t)fVal & (uint32_t)pConfig->fOperand) > 0));
        #endif
        break;
    }

    return true;
}

void CanInput::CheckTimeout()
{
    #if PRO_FEATURES // custom-pdm: switched off in the settings while on, it stayed on, and the output it drives with it
    if (!pConfig->bEnabled)
    {
        fVal = fOutput = 0;
        input.Release();
        return;
    }
    #endif

    if (!pConfig->bTimeoutEnabled)
        return;

    if (SYS_TIME - nLastRxTime > pConfig->nTimeout)
    {
        fVal = 0;
        fOutput = 0;
        #if PRO_FEATURES
        bTimedOut = true;
        #endif
    }
    #if PRO_FEATURES
    else
        bTimedOut = false;
    #endif
}