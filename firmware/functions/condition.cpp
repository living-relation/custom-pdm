#include "condition.h"
#include "dbc.h"

void Condition::Update()
{
    if (!pConfig->bEnabled)
    {
        fVal = 0;
        return;
    }

    switch(pConfig->eOperator)
    {
        case Operator::Equal:
            fVal = *pInput == pConfig->fArg;
            break;

        case Operator::NotEqual:
            fVal = *pInput != pConfig->fArg;
            break;

        case Operator::GreaterThan:
            fVal = *pInput > pConfig->fArg;
            break;

        case Operator::LessThan:
            fVal = *pInput < pConfig->fArg;
            break;

        case Operator::GreaterThanOrEqual:
            fVal = *pInput >= pConfig->fArg;
            break;

        case Operator::LessThanOrEqual:
            fVal = *pInput <= pConfig->fArg;
            break;

        case Operator::BitwiseAnd:
            #if PRO_FEATURES // custom-pdm: true is 1. The status message and the keypad lights only see a 1, stock gives the masked number
            fVal = (Dbc::MaskBits(*pInput) & Dbc::MaskBits(pConfig->fArg)) != 0;
            #else
            fVal = (uint16_t)(*pInput) & (uint16_t)(pConfig->fArg);
            #endif
            break;

        case Operator::BitwiseNand:
            #if PRO_FEATURES // custom-pdm: all 32 bits; stock looks at the lowest 16 only
            fVal = (Dbc::MaskBits(*pInput) & Dbc::MaskBits(pConfig->fArg)) == 0;
            #else
            fVal = !((uint16_t)(*pInput) & (uint16_t)(pConfig->fArg));
            #endif
            break;

        default:
            fVal = 0;
            break;
    }
}