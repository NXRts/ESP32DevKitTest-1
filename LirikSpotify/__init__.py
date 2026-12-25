"""Modul Penampil Lirik Spotify (via WiFi UDP dari PC Relay) untuk OLED Dual-Color."""

import socket  # type: ignore
import time
from wifi_helper import connect_wifi, disconnect_wifi

try:
    import ujson as json  # type: ignore
except ImportError:
    import json

UDP_PORT = 5005


def _wrap_text(text, max_chars=16, max_lines=3):
    """Pecah teks menjadi beberapa baris rapi sesuai lebar OLED (16 karakter)."""
    if not text:
        return []
    words = text.split()
    lines = []
    cur = ""
    for w in words:
        while len(w) > max_chars:
            if cur:
                lines.append(cur)
                cur = ""
                if len(lines) >= max_lines:
                    return lines
            lines.append(w[:max_chars])
            w = w[max_chars:]
            if len(lines) >= max_lines:
                return lines
        cand = (cur + " " + w) if cur else w
        if len(cand) <= max_chars:
            cur = cand
        else:
            lines.append(cur)
            cur = w
            if len(lines) >= max_lines:
                return lines
    if cur and len(lines) < max_lines:
        lines.append(cur)
    return lines


def _draw_header(oled, title, progress, scroll_tick):
    """Gambar judul lagu (teks berjalan) & progress bar di zona kuning (y=0..15)."""
    if len(title) <= 16:
        oled.text(title, 0, 2, 1)
    else:
        padded = title + "   *   "
        offset = scroll_tick % len(padded)
        view = (padded + padded)[offset : offset + 16]
        oled.text(view, 0, 2, 1)

    # Progress bar lagu di batas bawah zona kuning (y=13..15)
    oled.hline(0, 13, 128, 1)
    pct = max(0, min(100, int(progress)))
    fill_w = (pct * 128) // 100
    if fill_w > 0:
        oled.fill_rect(0, 14, fill_w, 2, 1)


def play(oled, should_stop=None):
    """Jalankan penerima lirik Spotify via UDP port 5005."""
    wlan, ssid = connect_wifi(oled, title="Lirik WiFi...")
    if ssid is None:
        oled.fill(0)
        oled.text("WiFi Gagal!", 16, 4, 1)
        oled.text("Cek wifi_helper", 4, 28, 1)
        oled.show()
        time.sleep_ms(1500)
        disconnect_wifi(wlan)
        return

    ip = wlan.ifconfig()[0]
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("0.0.0.0", UDP_PORT))
    sock.settimeout(0.05)

    state = {
        "t": "Spotify Ready",
        "l": "Jalankan pc_relay.py di PC",
        "n": "IP: " + ip,
        "p": 0,
    }
    scroll_tick = 0
    last_scroll_ms = time.ticks_ms()
    dirty = True

    try:
        while True:
            if should_stop is not None and should_stop():
                break

            try:
                data, _ = sock.recvfrom(1024)
                if data:
                    parsed = json.loads(data.decode("utf-8", "ignore"))
                    if isinstance(parsed, dict):
                        if parsed.get("clear"):
                            state["t"] = "Music Standby"
                            state["l"] = "Putar musik..."
                            state["n"] = "IP: " + ip
                            state["p"] = 0
                        else:
                            state["t"] = str(parsed.get("t", state["t"]))
                            state["l"] = str(parsed.get("l", ""))
                            state["n"] = str(parsed.get("n", ""))
                            state["p"] = parsed.get("p", 0)
                        dirty = True
            except OSError:
                pass

            now = time.ticks_ms()
            if len(state["t"]) > 16 and time.ticks_diff(now, last_scroll_ms) >= 280:
                scroll_tick += 1
                last_scroll_ms = now
                dirty = True

            if dirty:
                dirty = False
                oled.fill(0)
                if state["t"] or state["l"] or state["n"]:
                    _draw_header(oled, state["t"], state["p"], scroll_tick)

                    lines = _wrap_text(state["l"], max_chars=16, max_lines=3)
                    y = 20
                    for line in lines:
                        oled.text(line, 0, y, 1)
                        y += 10

                    if state["n"] and len(lines) <= 2:
                        oled.hline(0, 48, 128, 1)
                        nxt = _wrap_text(state["n"], max_chars=16, max_lines=1)
                        if nxt:
                            oled.text(nxt[0], 0, 52, 1)

                oled.show()
    finally:
        try:
            sock.close()
        except Exception:
            pass
        disconnect_wifi(wlan)
