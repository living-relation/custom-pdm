#pragma once

#include <cstdint>
#include "enums.h"

class Dbc
{
public:
    // Integer decode/encode without scaling
    static int32_t DecodeInt(const uint8_t *pData, uint8_t nStartBit, uint8_t nBitLength, ByteOrder eByteOrder = ByteOrder::LittleEndian, bool bSigned = false);
    static void EncodeInt(uint8_t *pData, int32_t nRawValue, uint8_t nStartBit, uint8_t nBitLength, ByteOrder eByteOrder = ByteOrder::LittleEndian);

    // Integer decode/encode with DBC-style scaling (value = raw * scale + offset)
    // Returns integer result, but uses float scale/offset to match DBC format
    static int32_t DecodeInt(const uint8_t *pData, uint8_t nStartBit, uint8_t nBitLength, float fScale, float fOffset = 0.0f, ByteOrder eByteOrder = ByteOrder::LittleEndian, bool bSigned = false);
    static void EncodeInt(uint8_t *pData, int32_t nValue, uint8_t nStartBit, uint8_t nBitLength, float fScale, float fOffset = 0.0f, ByteOrder eByteOrder = ByteOrder::LittleEndian);

    // IEEE 754 32-bit float decode/encode (raw float bits, must be byte-aligned)
    static float DecodeFloat(const uint8_t *pData, uint8_t nStartBit);
    static void EncodeFloat(uint8_t *pData, float fValue, uint8_t nStartBit);

    // Float decode/encode with float scaling (value = raw * scale + offset)
    static float DecodeFloat(const uint8_t *pData, uint8_t nStartBit, uint8_t nBitLength, float fScale = 1.0f, float fOffset = 0.0f, ByteOrder eByteOrder = ByteOrder::LittleEndian, bool bSigned = false);
    static void EncodeFloat(uint8_t *pData, float fValue, uint8_t nStartBit, uint8_t nBitLength, float fScale = 1.0f, float fOffset = 0.0f, ByteOrder eByteOrder = ByteOrder::LittleEndian);

    // custom-pdm: how many bytes a message needs to hold this signal (1 - 8). Little-endian counts up from the start bit;
    // big-endian starts at its highest bit and runs down, then on from the top of the next byte.
    static inline uint8_t BytesNeeded(uint8_t nStartBit, uint8_t nBitLength, ByteOrder eByteOrder)
    {
        int nLast = nStartBit + nBitLength - 1;
        if (eByteOrder == ByteOrder::BigEndian)
            nLast = (nStartBit / 8) * 8 + (7 - nStartBit % 8) + nBitLength - 1;
        return nLast > 63 ? 8 : nLast / 8 + 1;
    }

    // custom-pdm: a number as the bits of a mask test. Below 0 (and "not a number") no bit is set, as the chip does it.
    static inline uint32_t MaskBits(float fValue)
    {
        return !(fValue > 0.0f) ? 0 : fValue >= 4294967296.0f ? UINT32_MAX : (uint32_t)fValue;
    }

private:
    static int32_t DecodeLE(const uint8_t *pData, uint8_t nStartBit, uint8_t nBitLength, bool bSigned);
    static int32_t DecodeBE(const uint8_t *pData, uint8_t nStartBit, uint8_t nBitLength, bool bSigned);
    static void EncodeLE(uint8_t *pData, int32_t nRawValue, uint8_t nStartBit, uint8_t nBitLength);
    static void EncodeBE(uint8_t *pData, int32_t nRawValue, uint8_t nStartBit, uint8_t nBitLength);

    static float ApplyScaling(int32_t nRawValue, float fScale, float fOffset);
    static int32_t ReverseScaling(float fPhysicalValue, float fScale, float fOffset);
};
