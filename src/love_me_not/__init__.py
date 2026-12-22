"""Modul animasi OLED 'Love Me Not' (terpisah untuk proyek presentasi)."""

import os
import time

FRAMES_FILE = "love_me_not/frames.bin"
FRAME_SIZE = 1024  # 128 x 64 / 8
DEFAULT_FRAME_DELAY_MS = 127


def check_frames_file(oled, frames_path=FRAMES_FILE):
    """Pastikan file frames.bin tersedia di filesystem ESP32."""
    try:
        stat = os.stat(frames_path)
        if stat[6] < FRAME_SIZE:
            raise OSError("frames.bin kosong atau rusak")
    except OSError:
        oled.fill(0)
        oled.text("frames.bin", 20, 20, 1)
        oled.text("tidak ditemukan!", 6, 36, 1)
        oled.show()
        raise RuntimeError(f"Upload {frames_path} ke ESP32 terlebih dahulu.")


def play(oled, frame_delay_ms=DEFAULT_FRAME_DELAY_MS, should_stop=None):
    """Putar animasi Love Me Not di objek OLED yang sudah diinisialisasi.

    Args:
        oled: Instance SSD1306_I2C atau SH1106_I2C.
        frame_delay_ms: Jeda antar frame dalam milidetik.
        should_stop: Opsional callable () -> bool untuk keluar dari loop
                     (berguna saat pindah ke fitur presentasi lain).
    """
    check_frames_file(oled)
    buf = oled.buffer

    with open(FRAMES_FILE, "rb") as f:
        last_tick = time.ticks_ms()
        while True:
            if should_stop is not None and should_stop():
                break

            read_bytes = f.readinto(buf)
            if not read_bytes or read_bytes < FRAME_SIZE:
                f.seek(0)
                continue

            oled.show()

            elapsed = time.ticks_diff(time.ticks_ms(), last_tick)
            remaining = frame_delay_ms - elapsed
            if remaining > 0:
                time.sleep_ms(remaining)
            last_tick = time.ticks_ms()
