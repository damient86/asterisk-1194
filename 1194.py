#!/usr/bin/env python3
import datetime
import math
import os
import sys
import tempfile
import time

SOUND_DIR = "/var/lib/asterisk/sounds/1194"
TMP_DIR = "/dev/shm"
BYTES_PER_SEC = 16000  # 8000 Hz * 2 bytes (16-bit mono)


def read_agi_env():
    env = {}
    while True:
        line = sys.stdin.readline()
        if not line or line.strip() == "":
            break
        if ":" in line:
            k, v = line.strip().split(":", 1)
            env[k.strip()] = v.strip()
    return env


def agi_cmd(cmd):
    sys.stdout.write(cmd + "\n")
    sys.stdout.flush()
    return sys.stdin.readline().strip()


def cleanup_stale_temps(max_age_sec=60):
    now = time.time()
    try:
        entries = os.listdir(TMP_DIR)
    except OSError:
        return
    for entry in entries:
        if entry.startswith("1194_") and entry.endswith(".sln"):
            full_path = os.path.join(TMP_DIR, entry)
            try:
                if now - os.path.getmtime(full_path) > max_age_sec:
                    os.remove(full_path)
            except OSError:
                pass


def load_pcm(name):
    path = os.path.join(SOUND_DIR, f"{name}.sln")
    with open(path, "rb") as f:
        return f.read()


def build_ten_sec_buffer(target_dt):
    total_bytes = 10 * BYTES_PER_SEC  # 160,000 bytes = 10.000s
    stroke_pcm = load_pcm("stroke")
    stroke_len = len(stroke_pcm)

    # Keep Pip 3 finishing at 10.000s, with Pip 2 and Pip 1 spaced 1.0s apart
    pip3_start = max(0, total_bytes - stroke_len)
    pip2_start = max(0, pip3_start - BYTES_PER_SEC)
    pip1_start = max(0, pip2_start - BYTES_PER_SEC)

    guard_bytes = int(0.05 * BYTES_PER_SEC)
    speech_limit = max(0, pip1_start - guard_bytes)

    # Build ordered phrase list for target_dt
    words = []
    secs = target_dt.second
    mins = target_dt.minute
    hrs = target_dt.hour

    if hrs == 0:
        hrs = 12
    elif hrs > 12:
        hrs = hrs % 12

    words.append("thirdstroke")
    words.append(str(hrs))

    if mins == 0:
        words.append("oclock")
    elif 10 < mins < 20:
        words.append(str(mins))
    else:
        if mins >= 10:
            words.append(str(mins - (mins % 10)))
        if mins % 10 != 0:
            words.append(str(mins % 10))

    if secs == 0:
        words.append("precisely")
    else:
        words.append("and")
        words.append(str(secs))
        words.append("seconds")

    buf = bytearray(b"\x00" * total_bytes)
    cursor = int(1.00 * BYTES_PER_SEC)  # 50ms lead-in from start of buffer

    for name in words:
        pcm = load_pcm(name)
        if cursor >= speech_limit:
            break
        end = min(cursor + len(pcm), speech_limit)
        buf[cursor:end] = pcm[: end - cursor]
        cursor = end

    for p_start in (pip1_start, pip2_start, pip3_start):
        p_end = min(p_start + stroke_len, total_bytes)
        buf[p_start:p_end] = stroke_pcm[: p_end - p_start]

    return bytes(buf)


def wait_until_ts(target_ts):
    while True:
        diff = target_ts - time.time()
        if diff <= 0:
            break
        time.sleep(min(diff, 0.005))


def main():
    read_agi_env()
    cleanup_stale_temps()

    while True:
        now_ts = time.time()
        block_start_ts = math.floor(now_ts / 10.0) * 10.0
        if now_ts - block_start_ts > 0.25:
            block_start_ts += 10.0

        target_ts = block_start_ts + 10.0
        target_dt = datetime.datetime.fromtimestamp(target_ts)

        pcm_data = build_ten_sec_buffer(target_dt)

        with tempfile.NamedTemporaryFile(
            dir=TMP_DIR, prefix="1194_", suffix=".sln", delete=False
        ) as tf:
            tmp_path = tf.name
            tf.write(pcm_data)

        try:
            wait_until_ts(block_start_ts)
            no_ext = os.path.splitext(tmp_path)[0]
            res = agi_cmd(f'STREAM FILE "{no_ext}" ""')
            if "result=-1" in res:
                break
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)


if __name__ == "__main__":
    main()
