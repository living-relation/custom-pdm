#include "port.h"
#include "safety.h"
#include "mcu_utils.h"

static const CANConfig canConfig1000 =
{
    CAN_MCR_ABOM | CAN_MCR_AWUM | CAN_MCR_TXFP,
    /*
     For 36MHz http://www.bittiming.can-wiki.info/ gives us Pre-scaler=2, Seq 1=15 and Seq 2=2. Subtract '1' for register values
    */
    CAN_BTR_SJW(0) | CAN_BTR_BRP(1)  | CAN_BTR_TS1(14) | CAN_BTR_TS2(1),
};

static const CANConfig canConfig500 =
{
    CAN_MCR_ABOM | CAN_MCR_AWUM | CAN_MCR_TXFP,
    /*
     For 36MHz http://www.bittiming.can-wiki.info/ gives us Pre-scaler=4, Seq 1=15 and Seq 2=2. Subtract '1' for register values
    */
    CAN_BTR_SJW(0) | CAN_BTR_BRP(3)  | CAN_BTR_TS1(14) | CAN_BTR_TS2(1),
};

static const CANConfig canConfig250 =
{
    CAN_MCR_ABOM | CAN_MCR_AWUM | CAN_MCR_TXFP,
    /*
     For 36MHz http://www.bittiming.can-wiki.info/ gives us Pre-scaler=8, Seq 1=15 and Seq 2=2. Subtract '1' for register values
    */
    CAN_BTR_SJW(0) | CAN_BTR_BRP(7)  | CAN_BTR_TS1(14) | CAN_BTR_TS2(1),
};

static const CANConfig canConfig125 =
{
    CAN_MCR_ABOM | CAN_MCR_AWUM | CAN_MCR_TXFP,
    /*
     For 36MHz http://www.bittiming.can-wiki.info/ gives us Pre-scaler=16, Seq 1=15 and Seq 2=2. Subtract '1' for register values
    */
    CAN_BTR_SJW(0) | CAN_BTR_BRP(15)  | CAN_BTR_TS1(14) | CAN_BTR_TS2(1),
};

static const CANConfig canConfig100 =
{
    CAN_MCR_ABOM | CAN_MCR_AWUM | CAN_MCR_TXFP,
    /*
     For 36MHz http://www.bittiming.can-wiki.info/ gives us Pre-scaler=16, Seq 1=15 and Seq 2=2. Subtract '1' for register values
    */
    CAN_BTR_SJW(0) | CAN_BTR_BRP(19)  | CAN_BTR_TS1(14) | CAN_BTR_TS2(1),
};

const CANConfig &GetCanConfig(CanBitrate bitrate)
{
    switch (bitrate)
    {
    case CanBitrate::Bitrate_1000K:
        return canConfig1000;
    case CanBitrate::Bitrate_500K:
        return canConfig500;
    case CanBitrate::Bitrate_250K:
        return canConfig250;
    case CanBitrate::Bitrate_125K:
        return canConfig125;
    case CanBitrate::Bitrate_100K:
        return canConfig100;
    default:
        return canConfig500;
    }
    return canConfig500;
}

volatile adcsample_t adc1_samples[ADC1_NUM_CHANNELS] = {0};
// 0 = OutIS1 - ADC1_IN13 (PC3)
// 1 = OutIS2 - ADC1_IN12 (PC2)
// 2 = OutIS3 - ADC1_IN0  (PA0)
// 3 = OutIS4 - ADC1_IN1  (PA1)
// 4 = OutIS5 - ADC1_IN2  (PA2)
// 5 = OutIS6 - ADC1_IN4  (PA4)
// 6 = OutIS7 - ADC1_IN7  (PA7)
// 7 = OutIS8 - ADC1_IN14 (PC4)
// 8 = BattVolt - ADC1_IN3 (PA3)
// 9 = AnIn1 - ADC1_IN9 (PB1)
// 10 = TempSensor
// 11 = VRefInt

static const ADCConversionGroup adc1_cfg = {
    .circular = true,
    .num_channels = ADC1_NUM_CHANNELS,
    .end_cb = SafetyAdcScan,
    .error_cb = NULL,
    .cr1 = 0,
    .cr2 = ADC_CR2_SWSTART | ADC_CR2_CONT,
    .smpr1 = ADC_SMPR1_SMP_AN12(ADC_SAMPLE_15) |
             ADC_SMPR1_SMP_AN13(ADC_SAMPLE_15) |
             ADC_SMPR1_SMP_AN14(ADC_SAMPLE_15) |
             ADC_SMPR1_SMP_VBAT(ADC_SAMPLE_112) |
             ADC_SMPR1_SMP_VREF(ADC_SAMPLE_112),
    .smpr2 = ADC_SMPR2_SMP_AN0(ADC_SAMPLE_15) |
             ADC_SMPR2_SMP_AN1(ADC_SAMPLE_15) |
             ADC_SMPR2_SMP_AN2(ADC_SAMPLE_15) |
             ADC_SMPR2_SMP_AN3(ADC_SAMPLE_15) |
             ADC_SMPR2_SMP_AN4(ADC_SAMPLE_15) |
             ADC_SMPR2_SMP_AN7(ADC_SAMPLE_15) |
             ADC_SMPR2_SMP_AN9(ADC_SAMPLE_15),
    .htr = 0,
    .ltr = 0,
    .sqr1 = 0,
    .sqr2 = ADC_SQR2_SQ7_N(ADC_CHANNEL_IN7) |
            ADC_SQR2_SQ8_N(ADC_CHANNEL_IN14) |
            ADC_SQR2_SQ9_N(ADC_CHANNEL_IN3) |
            ADC_SQR2_SQ10_N(ADC_CHANNEL_IN9) |
            ADC_SQR2_SQ11_N(ADC_CHANNEL_VBAT) |
            ADC_SQR2_SQ12_N(ADC_CHANNEL_VREFINT),
    .sqr3 = ADC_SQR3_SQ1_N(ADC_CHANNEL_IN13) |
            ADC_SQR3_SQ2_N(ADC_CHANNEL_IN12) |
            ADC_SQR3_SQ3_N(ADC_CHANNEL_IN0) |
            ADC_SQR3_SQ4_N(ADC_CHANNEL_IN1) |
            ADC_SQR3_SQ5_N(ADC_CHANNEL_IN2) |
            ADC_SQR3_SQ6_N(ADC_CHANNEL_IN4)};

// custom-pdm: on the STM32F446 the temperature sensor is IN18 (ADC_CHANNEL_VBAT; VBATE stays off), not IN16
msg_t InitAdc()
{
    msg_t ret;
    ret = adcStart(&ADCD1, NULL);
    if (ret != HAL_RET_SUCCESS)
        return ret;

    adcSTM32EnableTSVREFE(); // Enable temp sensor and vref

    adcStartConversion(&ADCD1, &adc1_cfg, const_cast<adcsample_t*>(adc1_samples), ADC1_BUF_DEPTH);

    return HAL_RET_SUCCESS;
}

void DeInitAdc()
{
    adcStopConversion(&ADCD1);
    adcStop(&ADCD1);
}

uint16_t GetAdcRaw(AnalogChannel channel)
{
    return adc1_samples[static_cast<uint8_t>(channel)];
}

float GetBattVolt()
{
    // MCU vRef = 3.3v
    // 4095 counts full scale
    float mcuVolts = (GetVDDA() / 4095) * GetAdcRaw(AnalogChannel::BattVolt);

    const float rUpper = 47000;
    const float rLower = 4700;

    return mcuVolts * ((rUpper + rLower) / rLower);
}

float GetTemperature()
{
    // custom-pdm (presim): TS_CAL1 / TS_CAL2 are taken at VDDA = 3.3 V (DS Table 81): bring the count to 3.3 V first
    const float raw = (float)GetAdcRaw(AnalogChannel::TempSensor) * GetVDDA() / (float)STM32_CAL_VDDA;
    return (STM32_TS_CAL1_TEMP + ((raw - STM32_TS_CAL1) / (STM32_TS_CAL2 - STM32_TS_CAL1)) * (STM32_TS_CAL2_TEMP - STM32_TS_CAL1_TEMP));
}

float GetVDDA()
{
    uint16_t raw = GetAdcRaw(AnalogChannel::VRefInt);
    if (raw == 0)
        return 3.3; // No conversion yet, assume nominal

    return ((float)STM32_VREF_INT_CAL / (float)raw) * STM32_CAL_VDDA;
}

float GetAdcVolts(AnalogChannel channel)
{
    // Volts at the input-board wire (before the 10k/20k divider)
    return (GetVDDA() / 4095) * GetAdcRaw(channel) * ANALOG_IN_DIVIDER;
}
