import os
import time
import numpy as np
import sounddevice as sd
from collections import deque

RATIO = 7.0          # clap must be this many times louder than background
MIN_LEVEL = 0.08     # ignore spikes quieter than this
CLAPS_NEEDED = 3     # number of claps
WINDOW = 2.0         # all claps within this many seconds
MIN_DUR = 0.025      # spike must last at least this long (seconds)
MAX_DUR = 0.30       # ...and no longer than this
MIN_GAP = 0.25       # minimum time between claps
QUIET_AFTER = 0.6    # silence needed after the last clap before opening
MIN_BRIGHT = 0.4     # brightness: claps are high, coughs/voice are low
SHOW = False          # print spikes so you can tune

BRAVE = r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe"

SR = 44100
BLOCK = 512
BLOCK_SEC = BLOCK / SR

background = 0.01
clap_times = deque()
last_spike_time = 0.0
cooldown_until = 0.0
run_blocks = 0
run_peak = 0.0
run_bright = 0.0

def action():
    print(">>> CLAP PATTERN DETECTED!")
    try:
        os.startfile(BRAVE)
    except Exception as e:
        print("Could not open app:", e)

def callback(indata, frames, t, status):
    global background, run_blocks, run_peak, run_bright, last_spike_time
    x = indata[:, 0]
    hp = np.diff(x)
    level = float(np.sqrt(np.mean(hp ** 2)))
    raw = float(np.sqrt(np.mean(x ** 2)))
    now = time.time()

    spike = level > max(MIN_LEVEL, RATIO * background)

    if spike:
        run_blocks += 1
        last_spike_time = now
        if level > run_peak:
            run_peak = level
            run_bright = level / raw if raw > 0 else 0.0
    else:
        if run_blocks > 0:
            dur = run_blocks * BLOCK_SEC
            dur_ok = MIN_DUR <= dur <= MAX_DUR
            gap_ok = (not clap_times) or (now - clap_times[-1] >= MIN_GAP)
            bright_ok = run_bright >= MIN_BRIGHT
            good = dur_ok and gap_ok and bright_ok and now > cooldown_until
            if SHOW:
                verdict = "CLAP" if good else "ignored"
                print(f"{verdict}: dur={dur*1000:.0f}ms peak={run_peak:.3f} bright={run_bright:.2f}")
            if good:
                clap_times.append(now)
                while clap_times and now - clap_times[0] > WINDOW:
                    clap_times.popleft()
            run_blocks = 0
            run_peak = 0.0
            run_bright = 0.0
        background = 0.98 * background + 0.02 * level

with sd.InputStream(callback=callback, channels=1, samplerate=SR, blocksize=BLOCK):
    print("Listening... (Ctrl+C to stop)")
    while True:
        time.sleep(0.05)
        now = time.time()
        if len(clap_times) >= CLAPS_NEEDED and now - last_spike_time > QUIET_AFTER:
            action()
            clap_times.clear()
            cooldown_until = now + 3.0