#!/usr/bin/env python3
"""
ASCII Music Visualizer
マイク入力をリアルタイムでFFT解析し、ターミナルにスペクトラムを描画する
"""

import curses
import numpy as np
import sounddevice as sd
import time
from collections import deque

CHUNK = 1024
RATE = 44100
CHANNELS = 1

NUM_BARS = 60
SMOOTHING = 0.7

BARS = " ▁▂▃▄▅▆▇█"
COLORS = [
    (curses.COLOR_CYAN,    curses.COLOR_BLACK),
    (curses.COLOR_GREEN,   curses.COLOR_BLACK),
    (curses.COLOR_YELLOW,  curses.COLOR_BLACK),
    (curses.COLOR_RED,     curses.COLOR_BLACK),
    (curses.COLOR_MAGENTA, curses.COLOR_BLACK),
]

TITLE = "♪ ASCII MUSIC VISUALIZER ♪"
SUBTITLE = "[ q: 終了 | s: スタイル切替 | +/-: 感度調整 ]"

STYLES = ["spectrum", "wave", "mirror"]


def get_spectrum(data, num_bars, rate):
    samples = np.frombuffer(data, dtype=np.int16).astype(np.float32)
    fft = np.abs(np.fft.rfft(samples, n=2048))
    fft = fft[:len(fft) // 2]

    # 対数スケールでバンドに分割
    log_bins = np.logspace(np.log10(1), np.log10(len(fft)), num_bars + 1).astype(int)
    log_bins = np.clip(log_bins, 0, len(fft) - 1)

    bands = []
    for i in range(num_bars):
        lo, hi = log_bins[i], log_bins[i + 1]
        if lo >= hi:
            hi = lo + 1
        bands.append(np.mean(fft[lo:hi]))

    bands = np.array(bands)
    if bands.max() > 0:
        bands = bands / bands.max()
    return bands


def get_waveform(data, num_bars):
    samples = np.frombuffer(data, dtype=np.int16).astype(np.float32)
    if len(samples) == 0:
        return np.zeros(num_bars)
    indices = np.linspace(0, len(samples) - 1, num_bars).astype(int)
    wave = samples[indices]
    max_val = np.abs(wave).max()
    if max_val > 0:
        wave = wave / max_val
    return wave


def draw_spectrum(win, bars_smooth, height, width, sensitivity, color_pairs):
    bar_width = max(1, (width - 4) // len(bars_smooth))
    usable = bar_width * len(bars_smooth)
    x_offset = (width - usable) // 2

    for i, val in enumerate(bars_smooth):
        h = int(val * sensitivity * (height - 4))
        h = min(h, height - 4)
        x = x_offset + i * bar_width

        color_idx = min(int(val * sensitivity * len(color_pairs)), len(color_pairs) - 1)
        attr = curses.color_pair(color_idx + 1)

        for row in range(h):
            y = height - 2 - row
            if 2 <= y < height - 1 and 0 <= x < width - bar_width:
                segment = "█" * bar_width
                try:
                    win.addstr(y, x, segment, attr | curses.A_BOLD)
                except curses.error:
                    pass

        # ピーク文字
        if h > 0:
            peak_y = height - 2 - h
            if 2 <= peak_y < height - 1 and 0 <= x < width - bar_width:
                try:
                    win.addstr(peak_y, x, "▀" * bar_width,
                               curses.color_pair(len(color_pairs)) | curses.A_BOLD)
                except curses.error:
                    pass


def draw_wave(win, wave, height, width, color_pairs):
    mid = height // 2
    for x, val in enumerate(wave):
        px = x + 2
        if px >= width - 1:
            break
        y = int(mid - val * (height // 2 - 2))
        y = max(2, min(height - 2, y))

        color_idx = min(int(abs(val) * len(color_pairs)), len(color_pairs) - 1)
        attr = curses.color_pair(color_idx + 1)
        try:
            win.addstr(y, px, "●", attr | curses.A_BOLD)
        except curses.error:
            pass

    # 中心線
    try:
        win.addstr(mid, 2, "─" * (width - 4), curses.color_pair(1))
    except curses.error:
        pass


def draw_mirror(win, bars_smooth, height, width, sensitivity, color_pairs):
    bar_width = max(1, (width - 4) // len(bars_smooth))
    usable = bar_width * len(bars_smooth)
    x_offset = (width - usable) // 2
    mid = height // 2

    for i, val in enumerate(bars_smooth):
        h = int(val * sensitivity * (mid - 3))
        h = min(h, mid - 3)
        x = x_offset + i * bar_width

        color_idx = min(int(val * sensitivity * len(color_pairs)), len(color_pairs) - 1)
        attr = curses.color_pair(color_idx + 1) | curses.A_BOLD

        for row in range(h):
            for dy in [mid - 1 - row, mid + row]:
                if 2 <= dy < height - 1 and 0 <= x < width - bar_width:
                    try:
                        win.addstr(dy, x, "█" * bar_width, attr)
                    except curses.error:
                        pass


def main(stdscr):
    curses.curs_set(0)
    stdscr.nodelay(True)
    curses.start_color()
    curses.use_default_colors()

    for i, (fg, bg) in enumerate(COLORS):
        curses.init_pair(i + 1, fg, bg)

    audio_buffer = deque(maxlen=CHUNK)
    audio_buffer.extend([0.0] * CHUNK)

    def audio_callback(indata, frames, time_info, status):
        audio_buffer.extend(indata[:, 0].tolist())

    stream = sd.InputStream(
        samplerate=RATE,
        channels=CHANNELS,
        blocksize=CHUNK,
        callback=audio_callback,
    )

    bars_smooth = np.zeros(NUM_BARS)
    style_idx = 0
    sensitivity = 1.5
    frame_count = 0

    with stream:
        try:
            while True:
                key = stdscr.getch()
                if key == ord('q'):
                    break
                elif key == ord('s'):
                    style_idx = (style_idx + 1) % len(STYLES)
                elif key == ord('+') or key == ord('='):
                    sensitivity = min(sensitivity + 0.2, 5.0)
                elif key == ord('-'):
                    sensitivity = max(sensitivity - 0.2, 0.2)

                samples_f32 = np.array(list(audio_buffer), dtype=np.float32)
                data = (samples_f32 * 32767).astype(np.int16).tobytes()

                height, width = stdscr.getmaxyx()
                stdscr.erase()

                try:
                    stdscr.box()
                except curses.error:
                    pass

                title_x = max(0, (width - len(TITLE)) // 2)
                try:
                    stdscr.addstr(0, title_x, TITLE,
                                  curses.color_pair(3) | curses.A_BOLD)
                except curses.error:
                    pass

                style_name = f"[ {STYLES[style_idx].upper()} | 感度: {sensitivity:.1f} ]"
                try:
                    stdscr.addstr(1, (width - len(style_name)) // 2, style_name,
                                  curses.color_pair(1))
                except curses.error:
                    pass

                style = STYLES[style_idx]

                if style in ("spectrum", "mirror"):
                    spectrum = get_spectrum(data, NUM_BARS, RATE)
                    bars_smooth = bars_smooth * SMOOTHING + spectrum * (1 - SMOOTHING)
                    if style == "spectrum":
                        draw_spectrum(stdscr, bars_smooth, height, width, sensitivity, COLORS)
                    else:
                        draw_mirror(stdscr, bars_smooth, height, width, sensitivity, COLORS)
                else:
                    wave = get_waveform(data, width - 4)
                    draw_wave(stdscr, wave, height, width, COLORS)

                try:
                    stdscr.addstr(height - 1,
                                  max(0, (width - len(SUBTITLE)) // 2),
                                  SUBTITLE, curses.color_pair(1))
                except curses.error:
                    pass

                stdscr.refresh()
                frame_count += 1
                time.sleep(0.01)

        except Exception:
            pass


if __name__ == "__main__":
    try:
        curses.wrapper(main)
    except KeyboardInterrupt:
        pass
    print("終了しました。")
