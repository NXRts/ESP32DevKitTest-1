"""Uploader cepat & tahan-hang untuk ESP32: kompres RLE murni + pecah 16 KB + timeout."""

import math
import os
import subprocess
import sys
import tempfile
import time

PORT = "/dev/ttyUSB0"
PYTHON = os.path.join(".venv", "bin", "python")
CHUNK_SIZE = 16 * 1024  # 16 KB per chunk
MAX_RETRIES = 5


def rle_encode(data: bytes) -> bytes:
    """Kompresi PackBits RLE sederhana (tanpa butuh modul zlib di ESP32)."""
    out = bytearray()
    i = 0
    n = len(data)
    while i < n:
        if i + 2 < n and data[i] == data[i + 1] == data[i + 2]:
            val = data[i]
            run = 3
            while i + run < n and run < 130 and data[i + run] == val:
                run += 1
            out.append(0x80 | (run - 3))
            out.append(val)
            i += run
        else:
            start = i
            i += 1
            while i < n and (i - start) < 128:
                if i + 2 < n and data[i] == data[i + 1] == data[i + 2]:
                    break
                i += 1
            out.append((i - start) - 1)
            out.extend(data[start:i])
    return bytes(out)


def run_mpremote(args, timeout=25):
    cmd = [PYTHON, "-m", "mpremote", "connect", PORT] + args
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(cmd, returncode=124, stdout="", stderr="Timeout")


def run_with_retry(args, label, timeout=25):
    res = None
    for attempt in range(1, MAX_RETRIES + 1):
        res = run_mpremote(args, timeout=timeout)
        if res.returncode == 0:
            return
        print(f"  [!] {label} gagal/macet (percobaan {attempt}/{MAX_RETRIES}), ulangi...")
        time.sleep(0.8)
    if res is not None:
        print(res.stdout)
        print(res.stderr, file=sys.stderr)
    raise RuntimeError(f"Gagal menjalankan: {label}")


def main():
    frames_path = os.path.join("love_me_not", "frames.bin")
    with open(frames_path, "rb") as f:
        raw_data = f.read()

    compressed = rle_encode(raw_data)
    total_chunks = math.ceil(len(compressed) / CHUNK_SIZE)
    print(
        f"frames.bin: {len(raw_data)} B -> RLE: {len(compressed)} B "
        f"({total_chunks} bagian @16 KB)"
    )

    run_mpremote(["fs", "mkdir", ":love_me_not"], timeout=10)
    run_mpremote(["fs", "mkdir", ":JamDigital"], timeout=10)
    run_mpremote(["fs", "mkdir", ":AnimasiMata"], timeout=10)
    run_mpremote(["fs", "mkdir", ":CuacaLive"], timeout=10)
    run_mpremote(["fs", "mkdir", ":LirikSpotify"], timeout=10)
    run_mpremote(["fs", "mkdir", ":Music_Player"], timeout=10)

    with tempfile.TemporaryDirectory() as tmpdir:
        for idx in range(total_chunks):
            chunk = compressed[idx * CHUNK_SIZE : (idx + 1) * CHUNK_SIZE]
            local_part = os.path.join(tmpdir, f"r{idx}.bin")
            remote_part = f":love_me_not/r{idx}.bin"
            with open(local_part, "wb") as pf:
                pf.write(chunk)

            print(f"[{idx + 1}/{total_chunks}] Upload {remote_part} ({len(chunk)} B)...")
            run_with_retry(["fs", "cp", local_part, remote_part], remote_part, timeout=25)

    print("Menggabungkan & dekompres RLE menjadi :love_me_not/frames.bin di ESP32...")
    unpack_code = (
        "import os\n"
        f"n = {total_chunks}\n"
        "for i in range(n):\n"
        "    try: os.remove(f'love_me_not/z{i}.bin')\n"
        "    except OSError: pass\n"
        "zeros = b'\\x00' * 130\n"
        "ones = b'\\xff' * 130\n"
        "with open('love_me_not/frames.bin', 'wb') as out:\n"
        "    buf = bytearray()\n"
        "    for i in range(n):\n"
        "        p = f'love_me_not/r{i}.bin'\n"
        "        with open(p, 'rb') as inp:\n"
        "            buf.extend(inp.read())\n"
        "        pos = 0\n"
        "        blen = len(buf)\n"
        "        while pos < blen:\n"
        "            hdr = buf[pos]\n"
        "            if hdr & 0x80:\n"
        "                if pos + 1 >= blen: break\n"
        "                run = (hdr & 0x7F) + 3\n"
        "                val = buf[pos + 1]\n"
        "                if val == 0: out.write(zeros[:run])\n"
        "                elif val == 255: out.write(ones[:run])\n"
        "                else: out.write(bytes((val,)) * run)\n"
        "                pos += 2\n"
        "            else:\n"
        "                lit = hdr + 1\n"
        "                if pos + 1 + lit > blen: break\n"
        "                out.write(memoryview(buf)[pos + 1 : pos + 1 + lit])\n"
        "                pos += 1 + lit\n"
        "        buf = buf[pos:]\n"
        "for i in range(n):\n"
        "    try: os.remove(f'love_me_not/r{i}.bin')\n"
        "    except OSError: pass\n"
        "print('UNPACK OK:', os.stat('love_me_not/frames.bin')[6])\n"
    )
    run_with_retry(["exec", unpack_code], "dekompres RLE frames.bin", timeout=150)

    print("Upload modul fitur, driver OLED, main.py, dan sinkronisasi RTC...")
    run_with_retry(
        [
            "fs", "cp", "love_me_not/__init__.py", ":love_me_not/__init__.py",
            "+", "fs", "cp", "JamDigital/__init__.py", ":JamDigital/__init__.py",
            "+", "fs", "cp", "AnimasiMata/__init__.py", ":AnimasiMata/__init__.py",
            "+", "fs", "cp", "CuacaLive/__init__.py", ":CuacaLive/__init__.py",
            "+", "fs", "cp", "LirikSpotify/__init__.py", ":LirikSpotify/__init__.py",
            "+", "fs", "cp", "Music_Player/__init__.py", ":Music_Player/__init__.py",
            "+", "fs", "cp", "wifi_helper.py", ":wifi_helper.py",
            "+", "fs", "cp", "ssd1306.py", ":ssd1306.py",
            "+", "fs", "cp", "sh1106.py", ":sh1106.py",
            "+", "fs", "cp", "main.py", ":main.py",
            "+", "rtc", "--set",
            "+", "reset",
        ],
        "upload modul & reset",
        timeout=30,
    )
    print("SELESAI! Semua fitur sudah ter-upload dan ESP32 sudah di-reset.")


if __name__ == "__main__":
    main()
