#pragma once

void InitConfigExt();
bool WriteConfigExt();
bool ReadConfigExt();
extern bool bConfigBusError; // custom-pdm (MCU_SAFETY): the last ReadConfigExt got no answer from the FRAM (not: bad contents)