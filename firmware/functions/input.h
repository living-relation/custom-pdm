#pragma once

#include "port.h"
#include "enums.h"

class Input
{
public:
    Input()
    {
    }

    bool Check(InputMode eMode, bool bInvert, bool bVal);
    #if PRO_FEATURES
    void Release() { bOut = false; } // custom-pdm
    #endif

private:
    bool bOut;
    bool bLast;
};