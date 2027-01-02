#include "counter.h"
#include "dbc.h"
#include "edge.h"

void Counter::Update()
{
    if (!pConfig->bEnabled)
    {
        fVal = 0;
        return;
    }

    // Detect edges and store last states before any early return,
    // otherwise an edge is seen again every cycle (e.g. falling-edge reset stuck while low)
    bool bReset = Edge::Check(pConfig->eResetEdge, bLastReset, *pResetInput);
    bool bInc = Edge::Check(pConfig->eIncEdge, bLastInc, *pIncInput);
    bool bDec = Edge::Check(pConfig->eDecEdge, bLastDec, *pDecInput);

#if PRO_FEATURES
    // custom-pdm: hold-to-reset times the hold itself, from the moment the input comes on. Upstream timed it from the
    // last count, so a press later than nResetTime after the last one (or after power-up) was taken as a finished
    // hold: it reset the counter instead of counting, and every press after it did the same.
    if (*pIncInput && !bLastInc)
        nLastIncTime = SYS_TIME;
    if (*pDecInput && !bLastDec)
        nLastDecTime = SYS_TIME;
    // The release that ends a finished hold does not count (falling / both edges)
    if (bHeldInc && !*pIncInput)
        bInc = bHeldInc = false;
    if (bHeldDec && !*pDecInput)
        bDec = bHeldDec = false;
#endif

    bLastInc = *pIncInput;
    bLastDec = *pDecInput;
    bLastReset = *pResetInput;

    // Keep within range - covers startup (0) and min/max config changes
    if (fVal < pConfig->nMinCount)
        fVal = pConfig->nMinCount;
    if (fVal > pConfig->nMaxCount)
        fVal = pConfig->nMaxCount;

    // Reset
    if (bReset)
    {
        fVal = pConfig->nMinCount;
        return;
    }

    // Hold to reset
    if (pConfig->bHoldToReset)
    {
        if (*pIncInput && (SYS_TIME - nLastIncTime >= pConfig->nResetTime))
        {
#if PRO_FEATURES
            bHeldInc = true;
#endif
            fVal = pConfig->nMinCount;
            return;
        }

        if (*pDecInput && (SYS_TIME - nLastDecTime >= pConfig->nResetTime))
        {
#if PRO_FEATURES
            bHeldDec = true;
#endif
            fVal = pConfig->nMinCount;
            return;
        }
    }

    // Increment
    if (bInc)
    {
        if (fVal >= pConfig->nMaxCount)
            fVal = pConfig->bWrapAround ? pConfig->nMinCount : pConfig->nMaxCount;
        else
            fVal++;

#if !PRO_FEATURES
        nLastIncTime = SYS_TIME;
#endif
    }

    // Decrement
    if (bDec)
    {
        if (fVal <= pConfig->nMinCount)
            fVal = pConfig->bWrapAround ? pConfig->nMaxCount : pConfig->nMinCount;
        else
            fVal--;

#if !PRO_FEATURES
        nLastDecTime = SYS_TIME;
#endif
    }
}