"""Modul Jam Digital OLED Dual-Color (Kuning Atas, Biru Bawah) untuk ESP32."""

import time
from machine import RTC  # type: ignore

# --- KONFIGURASI ---
# Isi WiFi jika ingin sinkronisasi waktu otomatis via NTP (kosongkan untuk mode offline RTC)
WIFI_SSID = ""
WIFI_PASSWORD = ""
UTC_OFFSET_HOURS = 7  # WIB = UTC+7

# Waktu awal fallback jika mode offline / WiFi gagal (YYYY, MM, DD, HH, MM, SS)
DEFAULT_DATETIME = (2026, 12, 22, 16, 22, 0)

DAYS = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)

# Peta 7-segmen (A, B, C, D, E, F, G) untuk angka 0-9
_SEGMENTS = {
    "0": (1, 1, 1, 1, 1, 1, 0),
    "1": (0, 1, 1, 0, 0, 0, 0),
    "2": (1, 1, 0, 1, 1, 0, 1),
    "3": (1, 1, 1, 1, 0, 0, 1),
    "4": (0, 1, 1, 0, 0, 1, 1),
    "5": (1, 0, 1, 1, 0, 1, 1),
    "6": (1, 0, 1, 1, 1, 1, 1),
    "7": (1, 1, 1, 0, 0, 0, 0),
    "8": (1, 1, 1, 1, 1, 1, 1),
    "9": (1, 1, 1, 1, 0, 1, 1),
}


def _draw_digit(oled, ch, x, y, w=11, h=20, t=2):
    """Gambar satu digit 7-segmen tajam di layar OLED."""
    seg = _SEGMENTS.get(ch)
    if seg is None:
        return
    a, b, c, d, e, f, g = seg
    half_h = h // 2
    if a:
        oled.fill_rect(x + 1, y, w - 2, t, 1)
    if b:
        oled.fill_rect(x + w - t, y + 1, t, half_h - 2, 1)
    if c:
        oled.fill_rect(x + w - t, y + half_h + 1, t, half_h - 2, 1)
    if d:
        oled.fill_rect(x + 1, y + h - t, w - 2, t, 1)
    if e:
        oled.fill_rect(x, y + half_h + 1, t, half_h - 2, 1)
    if f:
        oled.fill_rect(x, y + 1, t, half_h - 2, 1)
    if g:
        oled.fill_rect(x + 1, y + half_h - 1, w - 2, t, 1)


def _draw_big_time(oled, time_str, x, y):
    """Gambar string waktu 'HH:MM:SS' menggunakan font 7-segmen besar."""
    cx = x
    for ch in time_str:
        if ch == ":":
            oled.fill_rect(cx + 1, y + 5, 3, 3, 1)
            oled.fill_rect(cx + 1, y + 12, 3, 3, 1)
            cx += 7
        else:
            _draw_digit(oled, ch, cx, y)
            cx += 13


def _draw_yellow_header(oled, day_name, synced, pulse):
    """Gambar header di zona kuning (y = 0..15): Hari + status + animasi pulse."""
    oled.text(day_name, 2, 4, 1)

    badge = "NTP" if synced else "WIB"
    oled.text(badge, 90, 4, 1)

    # Animasi indikator detak per detik di pojok kanan atas
    if pulse:
        oled.fill_rect(118, 5, 6, 6, 1)
    else:
        oled.rect(118, 5, 6, 6, 1)

    oled.hline(0, 15, 128, 1)


def _try_sync_ntp(oled):
    """Sinkronkan waktu via WiFi + NTP jika WIFI_SSID diisi."""
    if not WIFI_SSID:
        return False

    try:
        import network  # type: ignore
        import ntptime  # type: ignore

        oled.fill(0)
        oled.text("Sync WiFi...", 16, 4, 1)
        oled.text(WIFI_SSID[:15], 4, 28, 1)
        oled.show()

        wlan = network.WLAN(network.STA_IF)
        wlan.active(True)
        if not wlan.isconnected():
            wlan.connect(WIFI_SSID, WIFI_PASSWORD)
            for _ in range(20):
                if wlan.isconnected():
                    break
                time.sleep_ms(500)

        if wlan.isconnected():
            ntptime.settime()
            return True
    except Exception:
        pass
    return False


def _ensure_rtc_initialized(oled):
    """Pastikan RTC memiliki waktu valid (via NTP atau DEFAULT_DATETIME)."""
    if _try_sync_ntp(oled):
        return True

    rtc = RTC()
    now = rtc.datetime()
    # Jika tahun RTC masih default (< 2024), isi dengan DEFAULT_DATETIME
    if now[0] < 2024:
        yr, mo, dy, hr, mn, sc = DEFAULT_DATETIME
        # Hitung offset agar time.localtime() langsung menampilkan waktu lokal
        rtc.datetime((yr, mo, dy, 0, hr, mn, sc, 0))
    return False


def play(oled, should_stop=None):
    """Jalankan tampilan Jam Digital pada OLED 128x64 dual-color.

    Args:
        oled: Instance SSD1306_I2C atau SH1106_I2C.
        should_stop: Opsional callable () -> bool untuk keluar dari loop.
    """
    synced = _ensure_rtc_initialized(oled)
    tz_offset = UTC_OFFSET_HOURS * 3600 if synced else 0
    last_sec = -1

    while True:
        if should_stop is not None and should_stop():
            break

        yr, mo, dy, hr, mn, sc, wday, _ = time.localtime(time.time() + tz_offset)
        if sc != last_sec:
            last_sec = sc
            day_name = DAYS[wday] if 0 <= wday < 7 else "Today"
            time_str = "{:02d}:{:02d}:{:02d}".format(hr, mn, sc)
            date_str = "{:02d}/{:02d}/{:04d}".format(dy, mo, yr)

            oled.fill(0)
            # Zona Kuning (y = 0..15)
            _draw_yellow_header(oled, day_name, synced, (sc % 2) == 0)
            # Zona Biru (y = 16..63)
            _draw_big_time(oled, time_str, 19, 23)
            oled.text(date_str, 24, 50, 1)
            oled.show()

        time.sleep_ms(100)
