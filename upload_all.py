"""Uploader tahan-noise untuk ESP32: upload semua fitur + pecah frames.bin per 16 KB."""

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


def run_mpremote(args):
    cmd = [PYTHON, "-m", "mpremote", "connect", PORT] + args
    return subprocess.run(cmd, capture_output=True, text=True)


def run_with_retry(args, label):
    for attempt in range(1, MAX_RETRIES + 1):
        res = run_mpremote(args)
        if res.returncode == 0:
            return
        print(f"  [!] {label} gagal (percobaan {attempt}/{MAX_RETRIES}), ulangi...")
        time.sleep(0.8)
    print(res.stdout)
    print(res.stderr, file=sys.stderr)
    raise RuntimeError(f"Gagal menjalankan: {label}")


def main():
    frames_path = os.path.join("love_me_not", "frames.bin")
    with open(frames_path, "rb") as f:
        data = f.read()

    total_chunks = math.ceil(len(data) / CHUNK_SIZE)
    print(f"Total frames.bin: {len(data)} byte -> {total_chunks} bagian (@16 KB)")

    run_mpremote(["fs", "mkdir", ":love_me_not"])
    run_mpremote(["fs", "mkdir", ":JamDigital"])
    run_mpremote(["fs", "mkdir", ":AnimasiMata"])

    with tempfile.TemporaryDirectory() as tmpdir:
        for idx in range(total_chunks):
            chunk = data[idx * CHUNK_SIZE : (idx + 1) * CHUNK_SIZE]
            local_part = os.path.join(tmpdir, f"p{idx}.bin")
            remote_part = f":love_me_not/p{idx}.bin"
            with open(local_part, "wb") as pf:
                pf.write(chunk)

            print(f"[{idx + 1}/{total_chunks}] Upload {remote_part} ({len(chunk)} B)...")
            run_with_retry(["fs", "cp", local_part, remote_part], remote_part)

    print("Menggabungkan bagian menjadi :love_me_not/frames.bin di ESP32...")
    merge_code = (
        "import os\n"
        f"n = {total_chunks}\n"
        "with open('love_me_not/frames.bin', 'wb') as out:\n"
        "    for i in range(n):\n"
        "        p = f'love_me_not/p{i}.bin'\n"
        "        with open(p, 'rb') as inp:\n"
        "            out.write(inp.read())\n"
        "        os.remove(p)\n"
        "print('MERGE OK:', os.stat('love_me_not/frames.bin')[6])\n"
    )
    run_with_retry(["exec", merge_code], "gabung frames.bin")

    print("Upload modul fitur, driver OLED, main.py, dan sinkronisasi RTC...")
    run_with_retry(
        [
            "fs", "cp", "love_me_not/__init__.py", ":love_me_not/__init__.py",
            "+", "fs", "cp", "JamDigital/__init__.py", ":JamDigital/__init__.py",
            "+", "fs", "cp", "AnimasiMata/__init__.py", ":AnimasiMata/__init__.py",
            "+", "fs", "cp", "ssd1306.py", ":ssd1306.py",
            "+", "fs", "cp", "sh1106.py", ":sh1106.py",
            "+", "fs", "cp", "main.py", ":main.py",
            "+", "rtc", "--set",
            "+", "reset",
        ],
        "upload modul & reset",
    )
    print("SELESAI! Semua fitur sudah ter-upload dan ESP32 sudah di-reset.")


if __name__ == "__main__":
    main()
