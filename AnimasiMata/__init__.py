"""Modul Animasi Mata Robot (gaya Intellar/RoboEyes) untuk OLED Dual-Color 128x64."""

import time
import urandom  # type: ignore


def _fill_round_rect(oled, x, y, w, h, r, c=1):
    """Gambar persegi panjang bersudut membulat di framebuffer OLED."""
    x = int(x)
    y = int(y)
    w = int(w)
    h = int(h)
    r = int(r)
    if w <= 0 or h <= 0:
        return
    if r <= 0 or w < 4 or h < 4:
        oled.fill_rect(x, y, w, h, c)
        return
    if r * 2 > w:
        r = w // 2
    if r * 2 > h:
        r = h // 2

    # Bagian tengah & sisi lurus
    oled.fill_rect(x + r, y, w - 2 * r, h, c)
    oled.fill_rect(x, y + r, r, h - 2 * r, c)
    oled.fill_rect(x + w - r, y + r, r, h - 2 * r, c)

    # 4 sudut melingkar (Bresenham circle)
    cx_l = x + r
    cx_r = x + w - r - 1
    cy_t = y + r
    cy_b = y + h - r - 1
    f = 1 - r
    ddx = 1
    ddy = -2 * r
    dx = 0
    dy = r
    while dx < dy:
        if f >= 0:
            dy -= 1
            ddy += 2
            f += ddy
        dx += 1
        ddx += 2
        f += ddx
        oled.hline(cx_l - dx, cy_t - dy, dx + 1, c)
        oled.hline(cx_r, cy_t - dy, dx + 1, c)
        oled.hline(cx_l - dy, cy_t - dx, dy + 1, c)
        oled.hline(cx_r, cy_t - dx, dy + 1, c)
        oled.hline(cx_l - dx, cy_b + dy, dx + 1, c)
        oled.hline(cx_r, cy_b + dy, dx + 1, c)
        oled.hline(cx_l - dy, cy_b + dx, dy + 1, c)
        oled.hline(cx_r, cy_b + dx, dy + 1, c)


def _draw_cut_triangle(oled, x0, y0, x1, y1, x2, y2, c=0):
    """Isi segitiga sederhana (untuk kelopak marah/bahagia) dengan scanline."""
    pts = sorted([(int(x0), int(y0)), (int(x1), int(y1)), (int(x2), int(y2))], key=lambda p: p[1])
    (ax, ay), (bx, by), (cx, cy) = pts
    if cy == ay:
        return
    for y in range(ay, cy + 1):
        if y < by:
            xa = ax + (bx - ax) * (y - ay) // max(1, by - ay)
        else:
            xa = bx + (cx - bx) * (y - by) // max(1, cy - by)
        xb = ax + (cx - ax) * (y - ay) // (cy - ay)
        if xa > xb:
            xa, xb = xb, xa
        oled.hline(xa, y, xb - xa + 1, c)


def _lerp(cur, target, speed=0.35):
    return cur + (target - cur) * speed


def _draw_yellow_status(oled, mood_name, tick):
    """Tampilkan nama ekspresi & indikator di zona kuning (y = 0..15)."""
    oled.text("EYE:", 2, 4, 1)
    oled.text(mood_name, 36, 4, 1)
    if mood_name == "SLEEPY":
        z_x = 104 + (tick % 3) * 3
        oled.text("Zzz", z_x, 4, 1)
    elif mood_name == "HAPPY":
        oled.text("^^", 110, 4, 1)
    elif mood_name == "ANGRY":
        oled.text(">:<", 102, 4, 1)
    else:
        if (tick // 8) % 2 == 0:
            oled.fill_rect(120, 5, 5, 5, 1)
        else:
            oled.rect(120, 5, 5, 5, 1)
    oled.hline(0, 15, 128, 1)


def play(oled, should_stop=None):
    """Putar animasi mata robot yang otomatis berganti ekspresi."""
    moods = ("NORMAL", "HAPPY", "CURIOUS", "ANGRY", "SURPRISED", "SLEEPY", "WINK")
    mood_idx = 0
    mood = moods[0]

    # Posisi & ukuran dasar mata di zona biru (y = 16..63)
    base_lx, base_rx = 26.0, 68.0
    base_y = 22.0
    base_w, base_h = 34.0, 34.0

    lx, ly, lw, lh, lr = base_lx, base_y, base_w, base_h, 9.0
    rx, ry, rw, rh, rr = base_rx, base_y, base_w, base_h, 9.0

    tlx, tly, tlw, tlh, tlr = lx, ly, lw, lh, lr
    trx, try_, trw, trh, trr = rx, ry, rw, rh, rr

    now = time.ticks_ms()
    next_blink_ms = time.ticks_add(now, 2200)
    next_gaze_ms = time.ticks_add(now, 1400)
    next_mood_ms = time.ticks_add(now, 4000)
    blinking = False
    blink_end_ms = 0
    tick = 0

    while True:
        if should_stop is not None and should_stop():
            break

        now = time.ticks_ms()
        tick += 1

        # Ganti ekspresi otomatis tiap ~3.5 - 5 detik
        if time.ticks_diff(now, next_mood_ms) >= 0:
            mood_idx = (mood_idx + 1 + (urandom.getrandbits(2) % 2)) % len(moods)
            mood = moods[mood_idx]
            next_mood_ms = time.ticks_add(now, 3500 + (urandom.getrandbits(11) % 1800))

            # Reset target ke ukuran normal dulu
            tlx, tly, tlw, tlh, tlr = base_lx, base_y, base_w, base_h, 9.0
            trx, try_, trw, trh, trr = base_rx, base_y, base_w, base_h, 9.0

            if mood == "SURPRISED":
                tlw, tlh, tlr = 36.0, 38.0, 17.0
                trw, trh, trr = 36.0, 38.0, 17.0
                tly, try_ = 20.0, 20.0
            elif mood == "SLEEPY":
                tlh, trh = 12.0, 12.0
                tly, try_ = 34.0, 34.0
                tlr, trr = 4.0, 4.0
            elif mood == "CURIOUS":
                tlw, tlh, tlr = 36.0, 36.0, 10.0
                trw, trh, trr = 24.0, 24.0, 8.0
                try_ = 28.0
            elif mood == "WINK":
                trh, try_, trr = 5.0, 37.0, 2.0

        # Melirik acak saat mode NORMAL / CURIOUS
        if mood in ("NORMAL", "CURIOUS") and time.ticks_diff(now, next_gaze_ms) >= 0:
            gx = (urandom.getrandbits(4) % 15) - 7  # -7..+7 px
            gy = (urandom.getrandbits(3) % 7) - 3   # -3..+3 px
            tlx = base_lx + gx
            trx = base_rx + gx
            tly = base_y + gy
            try_ = (28.0 if mood == "CURIOUS" else base_y) + gy
            next_gaze_ms = time.ticks_add(now, 1100 + (urandom.getrandbits(10) % 1500))

        # Auto-blink natural
        if not blinking and mood not in ("SLEEPY", "WINK") and time.ticks_diff(now, next_blink_ms) >= 0:
            blinking = True
            blink_end_ms = time.ticks_add(now, 130)
            next_blink_ms = time.ticks_add(now, 2400 + (urandom.getrandbits(11) % 2500))
        elif blinking and time.ticks_diff(now, blink_end_ms) >= 0:
            blinking = False

        # Hitung target tinggi saat berkedip
        cur_tlh = 4.0 if blinking else tlh
        cur_trh = 4.0 if blinking else trh
        cur_tly = (tly + tlh / 2 - 2) if blinking else tly
        cur_try = (try_ + trh / 2 - 2) if blinking else try_

        # Interpolasi halus
        lx = _lerp(lx, tlx)
        ly = _lerp(ly, cur_tly)
        lw = _lerp(lw, tlw)
        lh = _lerp(lh, cur_tlh, 0.55 if blinking else 0.35)
        lr = _lerp(lr, tlr)

        rx = _lerp(rx, trx)
        ry = _lerp(ry, cur_try)
        rw = _lerp(rw, trw)
        rh = _lerp(rh, cur_trh, 0.55 if blinking else 0.35)
        rr = _lerp(rr, trr)

        oled.fill(0)
        _draw_yellow_status(oled, mood, tick)

        # Gambar kedua mata di zona biru
        _fill_round_rect(oled, lx, ly, lw, lh, lr, 1)
        _fill_round_rect(oled, rx, ry, rw, rh, rr, 1)

        # Efek kelopak tambahan untuk HAPPY & ANGRY
        if not blinking:
            if mood == "HAPPY":
                _fill_round_rect(oled, lx - 1, ly + lh * 0.45, lw + 2, lh, lr, 0)
                _fill_round_rect(oled, rx - 1, ry + rh * 0.45, rw + 2, rh, rr, 0)
            elif mood == "ANGRY":
                _draw_cut_triangle(oled, lx - 1, ly - 1, lx + lw + 1, ly - 1, lx + lw + 1, ly + 13, 0)
                _draw_cut_triangle(oled, rx - 1, ry - 1, rx + rw + 1, ry - 1, rx - 1, ry + 13, 0)

        oled.show()
        time.sleep_ms(30)
