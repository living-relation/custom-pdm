#include "blink_dial.h"
#include "dbc.h"

void BlinkDial::CheckMsg(uint64_t data)
{
    #if PRO_FEATURES // custom-pdm: byte 0 is only the ticks since the last message; the count is in bytes 1-2, its top in byte 3 (PKP-3500-SI-MT manual, 12)
    nCounter = (data >> 8) & 0xFFFF;
    #else
    nCounter = data & 0x7F;
    #endif
    nCounterMax = (data & 0xFF000000) >> 24;
}

void BlinkDial::Update()
{

    #if PRO_FEATURES // custom-pdm: no top count (0): one turn is 20 ticks
    const uint32_t nTop = nCounterMax ? nCounterMax : 20;
    const uint32_t nLit = pConfig->bEnabled ? (nCounter * 16 + nTop - 1) / nTop : 0;
    uint8_t nLedsToLight = nLit < 16 ? nLit : 16;
    #else
    uint8_t nLedsToLight = (nCounter * 16 + nCounterMax - 1) / nCounterMax; // Round up division
    #endif
    for (uint8_t i = 0; i < 16; i++)
    {
        uint8_t nLedIndex = (pConfig->nLedOffset + i) % 16; // Wrap around
        bLeds[nLedIndex] = (i < nLedsToLight);
    }

}