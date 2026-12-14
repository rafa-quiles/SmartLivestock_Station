
from machine import Pin
import time

class HX711:

    def __init__(self, dout, pd_sck, gain=128):
        self.dout = Pin(dout, Pin.IN)
        self.pd_sck = Pin(pd_sck, Pin.OUT, value=0)

        self.set_gain(gain)

    def set_gain(self, gain):
        if gain == 128:
            self.gain_pulses = 1
        elif gain == 64:
            self.gain_pulses = 3
        elif gain == 32:
            self.gain_pulses = 2
        else:
            raise ValueError("Invalid gain")

    def is_ready(self):
        return self.dout.value() == 0

    def read(self):
        start = time.ticks_ms()

        while not self.is_ready():
            if time.ticks_diff(time.ticks_ms(), start) > 2000:
                raise OSError("HX711 not ready")

            time.sleep_ms(1)

        value = 0

        for _ in range(24):
            self.pd_sck.value(1)
            time.sleep_us(1)

            value = (value << 1) | self.dout.value()

            self.pd_sck.value(0)
            time.sleep_us(1)

        for _ in range(self.gain_pulses):
            self.pd_sck.value(1)
            time.sleep_us(1)
            self.pd_sck.value(0)
            time.sleep_us(1)

        if value & 0x800000:
            value -= 0x1000000

        return value
