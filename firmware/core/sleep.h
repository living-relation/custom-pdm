#pragma once

#include "ch.h"
#include "hal.h"
#include "config.h"
#include "enums.h"

// Sleep management functions extracted from pdm.cpp

bool CheckEnterSleep();
#if PRO_FEATURES
void NoteToolRequest(); // custom-pdm: the PC tool sent a settings request
bool ToolAtWork();       // custom-pdm: USB cable in, or a settings request in the last 3 s
#endif
void EnterSleep();
void EnableLineEventWithPull(ioline_t line, InputPull pull);

#if WAKE_INPUT_PARAM
// custom-pdm (Dan B2): inputs of a wake-input mask that cannot be armed as wake sources (bit i = input i)
uint16_t WakeInputMaskBadBits(uint32_t mask);
// true = mask can be used; false = refused, and a CAN warning (type Warning, src Config) has been sent
bool CheckWakeInputMask(uint32_t mask);
#endif

#if SLEEP_LOW_POWER && WAKE_INPUT_PARAM
// custom-pdm (ADR-2026-12-24-sleep-input-hold): called on every RTC wake-up in STOP (interrupts masked, core on the
// 16 MHz HSI): wake inputs held low because battery level was on them go back to work once that is gone
void SleepInputsRtc();
#endif
