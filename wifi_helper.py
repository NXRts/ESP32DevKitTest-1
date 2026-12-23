"""Helper koneksi multi-WiFi untuk ESP32 (otomatis pilih SSID yang tersedia)."""

import time

# Daftar WiFi sesuai prioritas: ("SSID", "PASSWORD")
# Tambahkan WiFi lain di bawah ini jika dibutuhkan.
WIFI_LIST = [
    ("HASNA HOTSPOT", "zahracell"),
    ("WITH", "12345678"),
]


def _pick_candidates(wlan):
    """Urutkan kandidat dari WIFI_LIST berdasarkan hasil scan sekitar."""
    try:
        available = {item[0].decode("utf-8", "ignore") for item in wlan.scan()}
        matched = [entry for entry in WIFI_LIST if entry[0] in available]
        if matched:
            return matched
    except Exception:
        pass
    return list(WIFI_LIST)


def connect_wifi(oled=None, title="Sync WiFi...", subtitle="", timeout_ms=10000):
    """Coba konek ke salah satu WiFi di WIFI_LIST. Mengembalikan (wlan, ssid_terhubung)."""
    if not WIFI_LIST:
        return None, None

    import network  # type: ignore

    wlan = network.WLAN(network.STA_IF)
    wlan.active(False)
    time.sleep_ms(100)
    wlan.active(True)

    candidates = _pick_candidates(wlan)
    steps = max(1, timeout_ms // 500)

    for ssid, password in candidates:
        if not ssid:
            continue
        if oled is not None:
            oled.fill(0)
            oled.text(title[:16], 12, 4, 1)
            oled.text(ssid[:15], 4, 28, 1)
            if subtitle:
                oled.text(subtitle[:15], 4, 42, 1)
            oled.show()

        try:
            wlan.disconnect()
        except Exception:
            pass

        wlan.connect(ssid, password)
        for _ in range(steps):
            if wlan.isconnected() and wlan.ifconfig()[0] != "0.0.0.0":
                return wlan, ssid
            time.sleep_ms(500)

    return wlan, None


def disconnect_wifi(wlan):
    """Putuskan koneksi WiFi dan matikan radio STA untuk hemat daya."""
    if wlan is None:
        return
    try:
        wlan.disconnect()
        wlan.active(False)
    except Exception:
        pass
