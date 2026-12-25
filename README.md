# ESP32 MicroPython OLED Multi-Feature

Kumpulan fitur tampilan OLED 128×64 (I2C Dual-Color) untuk ESP32 menggunakan MicroPython. Tekan tombol **BOOT (`GPIO0`)** pada board ESP32 untuk berpindah mode.

## Fitur

- **`love_me_not/`** — Pemutar animasi OLED *Love Me Not* (370 frame dari `frames.bin`).
- **`JamDigital/`** — Jam digital 7-segmen + tanggal + status bar (mendukung mode offline RTC dan sinkronisasi WiFi NTP `UTC+7`).
- **`AnimasiMata/`** — Animasi mata robot prosedural (*auto-blink*, melirik acak, dan 7 ekspresi otomatis).
- **`CuacaLive/`** — Weather Station Live via Open-Meteo (suhu, kelembaban, kondisi cuaca, dan ikon beranimasi).
- **`LirikSpotify/`** — Penampil lirik Spotify tersinkronisasi dari PC Linux (`pc_relay.py`) ke ESP32 via WiFi UDP.
- **`Music_Player/`** — UI Music Player (mode preview/demo siap tes; siap dihubungkan ke DFPlayer Mini & MicroSD).

## Wiring (ESP32 → OLED I2C 128×64)

| Pin OLED | Pin ESP32 |
| :--- | :--- |
| `VCC` | `3V3` |
| `GND` | `GND` |
| `SDA` | `D21` (`GPIO21`) |
| `SCL` | `D22` (`GPIO22`) |

## Cara Flash & Upload (dari Root Folder)

```bash
# 1. Bersihkan total & flash firmware MicroPython
~/.platformio/packages/tool-esptool/esptool --chip esp32 --port /dev/ttyUSB0 erase-flash
~/.platformio/packages/tool-esptool/esptool --chip esp32 --port /dev/ttyUSB0 --baud 115200 write-flash -z 0x1000 firmware.bin

# 2. Tekan tombol EN sekali di ESP32, lalu upload semua fitur & sinkronkan jam
./.venv/bin/python upload_all.py
```
