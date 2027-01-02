#include "input.h"

bool Input::Check(InputMode eMode, bool bInvert, bool bVal)
{
    bVal = bVal ^ bInvert;

    #if PRO_FEATURES // custom-pdm: changed from latching to momentary with the switch off, it stayed on until the switch moved
    if (eMode == InputMode::Momentary)
        bOut = bVal;
    else
    #endif
    if (bVal != bLast)
    {
        if (eMode == InputMode::Momentary)
            bOut = bVal;
        else if ((eMode == InputMode::Latching) && 
                 (bVal == true))
            bOut = !bOut;
    }

    bLast = bVal;

    return bOut;
}