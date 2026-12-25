"""Relay Spotify/MPRIS Linux -> ESP32 OLED via WiFi UDP + lirik LRCLIB."""

import argparse
import json
import re
import socket
import subprocess
import time
import unicodedata
import urllib.parse
import urllib.request

try:
    import pykakasi  # type: ignore
    _KAKASI = pykakasi.kakasi()
except ImportError:
    _KAKASI = None

UDP_PORT = 5005
LRC_LINE_RE = re.compile(r"\[(\d+):(\d+(?:\.\d+)?)\](.*)")
JP_CHAR_RE = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")


def _to_oled_ascii(text):
    """Konversi Kanji/Hiragana/Katakana ke Romaji & rapikan ke ASCII untuk OLED."""
    if not text:
        return ""
    replacements = (
        ("’", "'"), ("‘", "'"), ("“", '"'), ("”", '"'),
        ("「", '"'), ("」", '"'), ("『", '"'), ("』", '"'),
        ("、", ", "), ("。", ". "), ("〜", "~"), ("～", "~"),
        ("・", " "), ("　", " "), ("–", "-"), ("—", "-"),
    )
    for src, dst in replacements:
        text = text.replace(src, dst)

    if _KAKASI is not None and JP_CHAR_RE.search(text):
        parts = []
        for item in _KAKASI.convert(text):
            rom = (item.get("hepburn") or item.get("orig") or "").strip()
            if rom:
                parts.append(rom)
        text = " ".join(parts)

    norm = unicodedata.normalize("NFKD", text)
    ascii_text = norm.encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", ascii_text).strip()


def _list_mpris_players():
    """Cari semua player MPRIS aktif di D-Bus session (prioritaskan Spotify & Metrolist)."""
    out = subprocess.check_output(
        [
            "gdbus", "call", "--session",
            "--dest", "org.freedesktop.DBus",
            "--object-path", "/org/freedesktop/DBus",
            "--method", "org.freedesktop.DBus.ListNames",
        ],
        text=True,
    )
    names = re.findall(r"org\.mpris\.MediaPlayer2\.[A-Za-z0-9_.-]+", out)
    def _rank(name):
        low = name.lower()
        if "spotify" in low:
            return (0, name)
        if "metrolist" in low:
            return (1, name)
        return (2, name)

    names.sort(key=_rank)
    return names


def _get_mpris_state(bus_name):
    """Ambil metadata, status play, dan posisi detik dari player MPRIS."""
    out = subprocess.check_output(
        [
            "gdbus", "call", "--session",
            "--dest", bus_name,
            "--object-path", "/org/mpris/MediaPlayer2",
            "--method", "org.freedesktop.DBus.Properties.GetAll",
            "org.mpris.MediaPlayer2.Player",
        ],
        text=True,
        stderr=subprocess.DEVNULL,
    )

    status_m = re.search(r"'PlaybackStatus':\s*<'([^']+)'>", out)
    status = status_m.group(1) if status_m else "Stopped"

    pos_m = re.search(r"'Position':\s*<(?:int64\s+)?(\d+)>", out)
    pos_sec = (int(pos_m.group(1)) / 1_000_000.0) if pos_m else 0.0

    title_m = re.search(r"'xesam:title':\s*<'([^']*)'>", out)
    title = title_m.group(1) if title_m else ""

    artist_m = re.search(r"'xesam:artist':\s*<\['([^']*)'", out)
    artist = artist_m.group(1) if artist_m else ""

    url_m = re.search(r"'xesam:url':\s*<'([^']*)'>", out)
    url = url_m.group(1) if url_m else ""

    len_m = re.search(r"'mpris:length':\s*<(?:uint64\s+|int64\s+)?(\d+)>", out)
    dur_sec = (int(len_m.group(1)) / 1_000_000.0) if len_m else 0.0

    bus_low = bus_name.lower()
    is_allowed = (
        ("spotify" in bus_low)
        or ("metrolist" in bus_low)
        or ("spotify.com" in url.lower())
    )

    return {
        "bus": bus_name,
        "status": status,
        "pos": pos_sec,
        "dur": dur_sec,
        "title": title,
        "artist": artist,
        "is_allowed": is_allowed,
    }


def _parse_lrc(lrc_text):
    """Parse string LRC menjadi list terurut [(detik, teks), ...]."""
    entries = []
    for raw_line in lrc_text.splitlines():
        matches = LRC_LINE_RE.findall(raw_line)
        if not matches:
            continue
        lyric = matches[-1][2].strip()
        for mins, secs, _ in matches:
            t = int(mins) * 60 + float(secs)
            entries.append((t, lyric))
    entries.sort(key=lambda item: item[0])
    return entries


def _fetch_lyrics(artist, title):
    """Ambil lirik tersinkronisasi dari LRCLIB.net."""
    if not title:
        return []
    headers = {"User-Agent": "ESP32-OLED-Lyrics/1.0"}
    qs = urllib.parse.urlencode({"artist_name": artist, "track_name": title})
    urls = [
        f"https://lrclib.net/api/get?{qs}",
        "https://lrclib.net/api/search?" + urllib.parse.urlencode({"q": f"{artist} {title}".strip()}),
    ]
    for url in urls:
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if isinstance(data, list) and data:
                data = data[0]
            if isinstance(data, dict):
                synced = data.get("syncedLyrics") or ""
                if synced:
                    return _parse_lrc(synced)
        except Exception:
            continue
    return []


def _current_lyric(entries, pos_sec):
    """Cari baris lirik aktif & baris berikutnya berdasarkan detik lagu."""
    if not entries:
        return "(Lirik tidak tersedia)", ""
    idx = -1
    for i, (ts, _) in enumerate(entries):
        if ts <= pos_sec + 0.3:
            idx = i
        else:
            break
    if idx < 0:
        return "...", entries[0][1]
    cur = entries[idx][1] or "..."
    nxt = entries[idx + 1][1] if (idx + 1 < len(entries)) else ""
    return cur, nxt


def main():
    parser = argparse.ArgumentParser(description="Kirim lirik Spotify/MPRIS ke ESP32 OLED via UDP.")
    parser.add_argument("--ip", default="255.255.255.255", help="IP ESP32 (default: broadcast LAN)")
    args = parser.parse_args()

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    if args.ip == "255.255.255.255":
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)

    cache = {}
    last_sent = None
    last_player = None
    last_seen_ts = time.monotonic()
    print(f"Relay aktif -> UDP {args.ip}:{UDP_PORT} (Spotify / Metrolist, Ctrl+C untuk berhenti)")

    while True:
        try:
            now_mono = time.monotonic()
            players = _list_mpris_players()
            state = None
            for p in players:
                st = _get_mpris_state(p)
                if st["is_allowed"] and st["title"]:
                    if state is None:
                        state = st
                    if st["status"] == "Playing":
                        state = st
                        break

            if state is not None:
                last_player = dict(state)
                last_seen_ts = now_mono
            elif last_player is not None:
                # Hanya pertahankan estimasi jika player berasal dari browser yang masih terbuka
                # (misal tab YouTube mengambil alih MPRIS). Jika aplikasi Spotify/Metrolist ditutup,
                # langsung bersihkan layar OLED.
                last_bus = last_player.get("bus", "").lower()
                is_browser = any(b in last_bus for b in ("firefox", "chrom", "brave", "opera", "edge"))
                browser_alive = is_browser and any(p.lower() == last_bus for p in players)
                if browser_alive and last_player["status"] == "Playing":
                    est_pos = last_player["pos"] + (now_mono - last_seen_ts)
                    if last_player["dur"] > 0 and est_pos >= last_player["dur"]:
                        last_player = None
                    else:
                        state = dict(last_player)
                        state["pos"] = est_pos
                else:
                    last_player = None

            if not state:
                payload = {"clear": True}
            else:
                key = (state["artist"], state["title"])
                if key not in cache:
                    print(f"Mencari lirik: {state['title']} - {state['artist']}")
                    cache[key] = _fetch_lyrics(state["artist"], state["title"])
                cur_line, nxt_line = _current_lyric(cache[key], state["pos"])
                pct = int((state["pos"] / state["dur"]) * 100) if state["dur"] > 0 else 0
                header = f"{state['title']} - {state['artist']}" if state["artist"] else state["title"]
                payload = {
                    "t": _to_oled_ascii(header),
                    "l": _to_oled_ascii(cur_line),
                    "n": _to_oled_ascii(nxt_line),
                    "p": pct,
                }

            msg = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            if msg != last_sent:
                sock.sendto(msg, (args.ip, UDP_PORT))
                last_sent = msg
        except KeyboardInterrupt:
            try:
                sock.sendto(b'{"clear":true}', (args.ip, UDP_PORT))
            except Exception:
                pass
            break
        except Exception as e:
            print("Relay error:", e)
        time.sleep(0.35)


if __name__ == "__main__":
    main()
