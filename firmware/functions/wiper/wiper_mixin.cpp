#include "wiper_intin.h"
#include "wiper.h"

void Wiper_MixIn::CheckInputs()
{
    if (wiper.eState == WiperState::Swipe)
        return;

    if (!wiper.GetOnSw())
    {
        #if PRO_FEATURES // custom-pdm: a wash with the switch off runs to its end (the speed number mode does the same at park)
        if (wiper.eState != WiperState::Parked && wiper.eState != WiperState::Wash)
        #else
        if (wiper.eState != WiperState::Parked)
        #endif
        {
            wiper.eState = WiperState::Parking;
        }
        
        return;
    }

    //Same logic as IntIn mode
    Wiper_IntIn::CheckInputs();
}