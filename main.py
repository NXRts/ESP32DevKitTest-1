"""Entry point utama ESP32 untuk fitur-fitur presentasi (ganti mode via tombol BOOT)."""

import time
from machine import Pin, SoftI2C, I2C  # type: ignore
import love_me_not
import JamDigital
import AnimasiMata
import CuacaLive
import LirikSpotify
import Music_Player

# --- KONFIGURASI HARDWARE ---
# Ganti ke "SH1106" jika tampilan OLED bergeser/bergaris
OLED_DRIVER = "SSD1306"
OLED_ADDR = 0x3C
WIDTH = 128
HEIGHT = 64

# Pin I2C ESP32 (SDA->D21, SCL->D22)
I2C_SCL_PIN = 22
I2C_SDA_PIN = 21
I2C_FREQ = 400_000

# Tombol BOOT bawaan ESP32 ada di GPIO0 (active LOW)
BOOT_BTN_PIN = 0
DEBOUNCE_MS = 300


class ModeSwitcher:
    """Deteksi tekanan tombol BOOT (GPIO0) berbasis interrupt + debounce."""

    def __init__(self, pin_num=BOOT_BTN_PIN, debounce_ms=DEBOUNCE_MS):
        self._debounce_ms = debounce_ms
        self._last_press_ms = 0
        self._requested = False
        self._btn = Pin(pin_num, Pin.IN, Pin.PULL_UP)
        self._btn.irq(trigger=Pin.IRQ_FALLING, handler=self._on_press)

    def _on_press(self, _pin):
        now = time.ticks_ms()
        if time.ticks_diff(now, self._last_press_ms) > self._debounce_ms:
            self._last_press_ms = now
            self._requested = True

    def should_stop(self):
        return self._requested

    def clear(self):
        self._requested = False


def init_i2c():
    """Inisialisasi I2C hardware dengan fallback SoftI2C."""
    try:
        return I2C(0, scl=Pin(I2C_SCL_PIN), sda=Pin(I2C_SDA_PIN), freq=I2C_FREQ)
    except Exception:
        return SoftI2C(scl=Pin(I2C_SCL_PIN), sda=Pin(I2C_SDA_PIN), freq=I2C_FREQ)


def init_oled(i2c):
    """Deteksi alamat I2C dan inisialisasi driver OLED."""
    devices = i2c.scan()
    addr = OLED_ADDR
    if addr not in devices:
        for candidate in (0x3C, 0x3D):
            if candidate in devices:
                addr = candidate
                break
        else:
            found = [hex(d) for d in devices]
            raise RuntimeError(
                f"OLED tidak ditemukan. Terdeteksi: {found}. "
                "Cek kabel SDA->D21, SCL->D22, VCC->3V3, GND->GND."
            )

    if OLED_DRIVER.upper() == "SH1106":
        from sh1106 import SH1106_I2C

        return SH1106_I2C(WIDTH, HEIGHT, i2c, addr=addr)

    from ssd1306 import SSD1306_I2C

    return SSD1306_I2C(WIDTH, HEIGHT, i2c, addr=addr)


def main():
    i2c = init_i2c()
    oled = init_oled(i2c)
    switcher = ModeSwitcher()

    features = [
        love_me_not.play,
        JamDigital.play,
        AnimasiMata.play,
        CuacaLive.play,
        LirikSpotify.play,
        Music_Player.play,
    ]
    idx = 0

    while True:
        switcher.clear()
        features[idx](oled, should_stop=switcher.should_stop)
        idx = (idx + 1) % len(features)


if __name__ == "__main__":
    main()
