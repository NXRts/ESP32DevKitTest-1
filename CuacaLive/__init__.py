"""Modul Weather Station Live (Open-Meteo HTTP) untuk OLED Dual-Color 128x64."""

import time
from wifi_helper import connect_wifi, disconnect_wifi

try:
    import ujson as json  # type: ignore
except ImportError:
    import json

# --- KONFIGURASI ---
# Daftar WiFi diatur di wifi_helper.py (WIFI_LIST)
# Lokasi default (Jakarta). Bisa diganti sesuai koordinat kota Anda.
CITY_NAME = "Kerjo"
LATITUDE = "-7.5403"
LONGITUDE = "111.0608"

REFRESH_INTERVAL_MS = 300_000  # Refresh tiap 5 menit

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
    "-": (0, 0, 0, 0, 0, 0, 1),
}


def _draw_digit(oled, ch, x, y, w=9, h=16, t=2):
    """Gambar satu digit 7-segmen ukuran sedang."""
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


def _draw_temp(oled, temp_val, x, y):
    """Gambar suhu besar misalnya '29°C'."""
    s = str(int(round(temp_val)))
    cx = x
    for ch in s:
        _draw_digit(oled, ch, cx, y)
        cx += 11
    # Simbol derajat kecil + huruf C
    oled.rect(cx + 1, y + 1, 4, 4, 1)
    oled.text("C", cx + 7, y + 2, 1)


def _fill_circle(oled, cx, cy, r, c=1):
    """Gambar lingkaran penuh untuk ikon awan & matahari."""
    for dy in range(-r, r + 1):
        dx = int((r * r - dy * dy) ** 0.5)
        oled.hline(cx - dx, cy + dy, 2 * dx + 1, c)


def _draw_cloud(oled, x, y):
    """Gambar ikon awan di (x, y)."""
    _fill_circle(oled, x + 10, y + 12, 7, 1)
    _fill_circle(oled, x + 19, y + 9, 9, 1)
    _fill_circle(oled, x + 28, y + 13, 6, 1)
    oled.fill_rect(x + 10, y + 12, 19, 8, 1)


def _draw_sun(oled, cx, cy, tick):
    """Gambar ikon matahari dengan sinar berkedip."""
    _fill_circle(oled, cx, cy, 8, 1)
    rays = (
        (0, -13), (0, 13), (-13, 0), (13, 0),
        (-9, -9), (9, -9), (-9, 9), (9, 9),
    )
    offset = tick % 2
    for i, (dx, dy) in enumerate(rays):
        if (i + offset) % 2 == 0:
            oled.fill_rect(cx + dx - 1, cy + dy - 1, 3, 3, 1)


def _weather_label(code):
    """Terjemahkan WMO weather code ke label singkat & kategori ikon."""
    if code in (0, 1):
        return "Cerah", "SUN"
    if code in (2, 3):
        return "Berawan", "CLOUD"
    if code in (45, 48):
        return "Berkabut", "FOG"
    if code in (51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82):
        return "Hujan", "RAIN"
    if code in (95, 96, 99):
        return "Badai", "STORM"
    return "Mendung", "CLOUD"


def _draw_weather_icon(oled, kind, tick):
    """Gambar ikon cuaca beranimasi di sisi kiri zona biru."""
    if kind == "SUN":
        _draw_sun(oled, 22, 38, tick)
    elif kind == "CLOUD":
        _draw_cloud(oled, 4, 24)
    elif kind == "FOG":
        _draw_cloud(oled, 4, 20)
        shift = (tick % 3) * 2
        oled.hline(8 + shift, 44, 24, 1)
        oled.hline(12 - shift, 49, 22, 1)
    elif kind == "RAIN":
        _draw_cloud(oled, 4, 20)
        drop_y = 43 + (tick % 3) * 3
        for dx in (11, 19, 27):
            oled.vline(dx, drop_y, 4, 1)
    elif kind == "STORM":
        _draw_cloud(oled, 4, 20)
        if tick % 2 == 0:
            oled.line(21, 41, 16, 48, 1)
            oled.line(16, 48, 22, 48, 1)
            oled.line(22, 48, 17, 56, 1)


def _fetch_open_meteo():
    """Ambil data cuaca terkini dari Open-Meteo via HTTP socket."""
    import socket  # type: ignore

    host = "api.open-meteo.com"
    path = (
        "/v1/forecast?latitude=" + LATITUDE
        + "&longitude=" + LONGITUDE
        + "&current=temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m"
    )
    req = (
        "GET " + path + " HTTP/1.0\r\n"
        "Host: " + host + "\r\n"
        "Connection: close\r\n\r\n"
    )
    s = None
    try:
        addr = socket.getaddrinfo(host, 80)[0][-1]
        s = socket.socket()
        s.settimeout(6)
        s.connect(addr)
        s.send(req.encode())

        chunks = []
        while True:
            part = s.recv(512)
            if not part:
                break
            chunks.append(part)

        raw = b"".join(chunks).decode("utf-8", "ignore")
        body_idx = raw.find("\r\n\r\n")
        if body_idx < 0:
            return None
        data = json.loads(raw[body_idx + 4 :])
        cur = data.get("current", {})
        return {
            "temp": cur.get("temperature_2m", 0),
            "hum": cur.get("relative_humidity_2m", 0),
            "code": cur.get("weather_code", 0),
            "wind": cur.get("wind_speed_10m", 0),
        }
    except Exception as e:
        print("Weather fetch error:", e)
        return None
    finally:
        if s is not None:
            try:
                s.close()
            except Exception:
                pass


def _update_weather(oled):
    """Konek WiFi, ambil data cuaca, lalu matikan WiFi."""
    wlan = None
    try:
        wlan, ssid = connect_wifi(oled, title="Cek Cuaca...", subtitle=CITY_NAME)
        if ssid is None:
            return None

        return _fetch_open_meteo()
    except Exception as e:
        print("Weather WiFi error:", e)
        return None
    finally:
        disconnect_wifi(wlan)


def play(oled, should_stop=None):
    """Jalankan tampilan Weather Station Live pada OLED dual-color."""
    weather = _update_weather(oled)
    last_fetch = time.ticks_ms()
    tick = 0

    while True:
        if should_stop is not None and should_stop():
            break

        now = time.ticks_ms()
        if time.ticks_diff(now, last_fetch) >= REFRESH_INTERVAL_MS:
            fresh = _update_weather(oled)
            if fresh is not None:
                weather = fresh
            last_fetch = time.ticks_ms()

        oled.fill(0)
        # Zona Kuning (y = 0..15)
        oled.text(CITY_NAME[:10], 2, 4, 1)
        if weather is None:
            oled.text("OFFLINE", 72, 4, 1)
        else:
            oled.text("LIVE", 88, 4, 1)
            if (tick // 2) % 2 == 0:
                oled.fill_rect(121, 5, 5, 5, 1)
            else:
                oled.rect(121, 5, 5, 5, 1)
        oled.hline(0, 15, 128, 1)

        # Zona Biru (y = 16..63)
        if weather is None:
            oled.text("Gagal muat data", 4, 26, 1)
            oled.text("Cek daftar WiFi", 4, 42, 1)
        else:
            label, kind = _weather_label(weather["code"])
            _draw_weather_icon(oled, kind, tick)
            _draw_temp(oled, weather["temp"], 48, 20)
            oled.text(label[:10], 48, 40, 1)
            oled.text("Hum:{}%".format(int(weather["hum"])), 48, 52, 1)

        oled.show()
        tick += 1
        time.sleep_ms(300)
