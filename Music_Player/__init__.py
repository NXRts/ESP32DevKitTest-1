"""Modul Music Player 'Piringan Hitam' untuk ESP32 MicroPython + OLED 128x64."""

import math
import time

# Font 5x7 (per kolom), karakter ASCII spasi (32) sampai Z (90)
FONT = bytes.fromhex(
    "0000000000" "00005F0000" "0007000700" "147F147F14" "242A7F2A12" "2313086462"
    "3649552250" "0005030000" "001C224100" "0041221C00" "14083E0814" "08083E0808"
    "0050300000" "0808080808" "0060600000" "2010080402" "3E5149453E" "00427F4000"
    "4261514946" "2141454B31" "1814127F10" "2745454539" "3C4A494930" "0171090503"
    "3649494936" "064949291E" "0036360000" "0056360000" "0814224100" "1414141414"
    "0041221408" "0201510906" "324979413E" "7E1111117E" "7F49494936" "3E41414122"
    "7F4141221C" "7F49494941" "7F09090901" "3E4149497A" "7F0808087F" "00417F4100"
    "2040413F01" "7F08142241" "7F40404040" "7F020C027F" "7F0408107F" "3E4141413E"
    "7F09090906" "3E4151215E" "7F09192946" "4649494931" "01017F0101" "3F4040403F"
    "1F2040201F" "3F4038403F" "6314081463" "0708700807" "6151494543"
)

DEMO_TRACKS = (
    ("MIDNIGHT CITY", 225),
    ("DEMO", 180),
    ("NEON SYNTH", 210),
)


def _teks(oled, s, x, y, k=1, kiri=0, kanan=128):
    for ch in s.upper():
        n = ord(ch) - 32
        if not 0 <= n <= 58:
            n = 31  # karakter tak dikenal jadi "?"
        for c in range(5):
            px = x + c * k
            if kiri <= px and px + k <= kanan:
                bits = FONT[n * 5 + c]
                for r in range(7):
                    if bits >> r & 1:
                        oled.fill_rect(px, y + r * k, k, k, 1)
        x += 6 * k


def _busur(oled, cx, cy, r, awal, akhir):
    for a in range(awal, akhir + 1, 3):
        t = math.radians(a)
        oled.pixel(round(cx + r * math.cos(t)), round(cy + r * math.sin(t)), 1)


def _bulat(oled, cx, cy, r, c=1):
    for dy in range(-r, r + 1):
        dx = int(math.sqrt(r * r + r - dy * dy))
        oled.hline(cx - dx, cy + dy, 2 * dx + 1, c)


def _piringan(oled, sudut):
    _busur(oled, 22, 22, 21, 0, 359)
    for r in (17, 13):  # alur berputar
        for a in (20, 200):
            _busur(oled, 22, 22, r, a + sudut, a + sudut + 100)
    _bulat(oled, 22, 22, 8)
    _bulat(oled, 22, 22, 2, 0)
    oled.fill_rect(44, 1, 5, 5, 1)  # tonearm
    oled.line(46, 3, 46, 18, 1)
    oled.line(46, 18, 36, 30, 1)
    oled.fill_rect(34, 29, 4, 4, 1)


def _judul_lagu(oled, judul, tick):
    lebar = len(judul) * 12
    if lebar - 2 <= 73:
        _teks(oled, judul, 54, 1, 2)
    else:  # judul panjang: bergeser halus
        putaran = lebar + 24
        x = 54 - (tick * 2) % putaran
        _teks(oled, judul, x, 1, 2, 54, 128)
        _teks(oled, judul, x + putaran, 1, 2, 54, 128)


def _gelombang(oled, tick, playing):
    dasar = (3, 5, 8, 6, 10, 12, 7, 9, 11, 6, 8, 12, 9, 5, 7, 10, 6, 4)
    for i in range(18):
        if playing:
            h = int(dasar[i] * (0.8 + 0.2 * math.cos(tick * 0.6 + i * 1.7)))
        else:
            h = 0
        h = h // 2 + 1
        oled.fill_rect(54 + i * 4, 36 - h, 3, 2 * h + 1, 1)
    oled.hline(54, 36, 73, 0)


def _kontrol(oled, playing):
    for i in range(4):
        oled.vline(40 + i, 60 - i, 2 * i + 1, 1)  # prev
        oled.vline(44 + i, 60 - i, 2 * i + 1, 1)
        oled.vline(83 - i, 60 - i, 2 * i + 1, 1)  # next
        oled.vline(87 - i, 60 - i, 2 * i + 1, 1)
    oled.fill_rect(58, 53, 12, 11, 1)  # tombol tengah
    oled.fill_rect(56, 55, 16, 7, 1)
    oled.fill_rect(57, 54, 14, 9, 1)
    if playing:  # ikon pause
        oled.fill_rect(60, 55, 3, 7, 0)
        oled.fill_rect(65, 55, 3, 7, 0)
    else:  # ikon play
        for i in range(6):
            oled.vline(61 + i, 55 + i // 2 + (i > 3), max(1, 7 - i - (i % 2 == 0)), 0)


def _waktu(detik):
    return "{:02d}:{:02d}".format(detik // 60, detik % 60)


def gambar(oled, judul, nomor, jumlah, detik, total, playing, tick):
    """Render seluruh tampilan Music Player piringan hitam ke OLED."""
    oled.fill(0)
    _piringan(oled, (tick * 12) % 360 if playing else 0)
    _judul_lagu(oled, judul, tick)
    _teks(oled, "TRAK {:02d}/{:02d}".format(nomor, jumlah), 54, 18)
    _gelombang(oled, tick, playing)

    # progress bar
    for x in range(1, 127, 3):
        oled.pixel(x, 48, 1)
    p = 1 + 125 * min(detik, total) // max(total, 1)
    oled.fill_rect(1, 47, p, 3, 1)
    _bulat(oled, p, 48, 3)
    oled.pixel(p, 48, 0)

    _teks(oled, _waktu(detik), 0, 56)
    _teks(oled, _waktu(total), 99, 56)
    _kontrol(oled, playing)
    oled.show()


def play(oled, should_stop=None):
    """Jalankan UI Music Player piringan hitam (mode demo sampai DFPlayer dipasang)."""
    idx = 0
    detik = 0
    tick = 0
    terakhir = time.ticks_ms()

    while True:
        if should_stop is not None and should_stop():
            break

        judul, total = DEMO_TRACKS[idx]
        gambar(oled, judul, idx + 1, len(DEMO_TRACKS), detik, total, True, tick)
        tick += 1

        now = time.ticks_ms()
        if time.ticks_diff(now, terakhir) >= 1000:
            terakhir = time.ticks_add(terakhir, 1000)
            detik += 1
            if detik > total:
                detik = 0
                idx = (idx + 1) % len(DEMO_TRACKS)

        time.sleep_ms(50)
