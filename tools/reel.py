#!/usr/bin/env python3
"""Turn a WORLDORA card (1080x1350 JPG from card.py) into a short (default 7 s)
Instagram Reel (1080x1920 MP4, H.264 + soft generated music).

Optional hook (strongly recommended, it is what stops the scroll and it becomes
the cover/grid thumbnail): --hook="هزة قبالة صيدا"  [--tag="لبنان" | --tag="عاجل"]
The hook is shown big for the first ~1.3 s, then the card takes over.
Example: python3 tools/reel.py card.jpg out.mp4 7 news --hook="..." --tag="لبنان"

Usage: python3 tools/reel.py card.jpg out.mp4 [seconds] [sound]

sound: news (default, soft ambient pad) or a weather condition from card.py:
  rain   - rainfall + slow, calm minor piano-like notes
  storm  - heavier rain + distant thunder rumble + low notes
  cloud  - soft wind + warm gentle notes
  partly - light breeze + bright gentle notes
  sun    - bright, cheerful music-box style melody
  snow   - soft wind + high bell-like chimes
Real music tracks in tools/music/ are used when one is mapped to the sound
(see MUSIC below); otherwise a generated soundscape is used as a fallback.
"""
import os, subprocess, sys
import cv2
import numpy as np

W, H, FPS = 1080, 1920, 30
ACCENT = (255, 196, 64)  # BGR of the site accent blue


def _pluck(notes, step, start=0.3, decay=2.2, amp=0.09, secs=8.0):
    """aevalsrc expression for decaying piano/marimba-like notes."""
    terms, t0, i = [], start, 0
    while t0 < secs - 0.8:
        f = notes[i % len(notes)]
        d = f"(t-{t0:.2f})"
        terms.append(f"if(gte(t,{t0:.2f}),{amp}*(sin(2*PI*{f}*{d})+0.35*sin(4*PI*{f}*{d})"
                     f"+0.12*sin(6*PI*{f}*{d}))*exp(-{decay}*{d}),0)")
        t0 += step
        i += 1
    return "+".join(terms)


# A minor / C major pentatonic note sets (Hz)
_MINOR_LOW = [220.0, 261.63, 329.63, 293.66, 261.63, 196.0, 220.0, 164.81]
_WARM = [261.63, 329.63, 392.0, 329.63, 293.66, 392.0, 440.0, 392.0]
_BRIGHT = [523.25, 659.25, 783.99, 659.25, 587.33, 783.99, 880.0, 783.99, 659.25, 523.25]
_BELLS = [1046.5, 1318.5, 1567.98, 1318.5, 1174.66, 1567.98]


def _audio(sound, secs):
    """Return an ffmpeg filter_complex that produces the soundtrack as [a]."""
    fade = f"afade=t=in:d=1,afade=t=out:st={secs-1.2}:d=1.2"
    def noise(color, amp, hp, lp, trem=None):
        f = f"anoisesrc=c={color}:a={amp}:d={secs}:r=44100,highpass=f={hp},lowpass=f={lp}"
        if trem:
            f += f",tremolo=f={trem}:d=0.5"
        return f
    def music(expr):
        return f"aevalsrc='{expr}':s=44100:d={secs},aecho=0.8:0.6:180:0.25"
    if sound == "rain":
        parts = [noise("pink", 0.22, 500, 7000), music(_pluck(_MINOR_LOW, 1.0, decay=1.6, amp=0.11, secs=secs))]
    elif sound == "storm":
        thunder = (f"anoisesrc=c=brown:a=0.9:d={secs}:r=44100,lowpass=f=180,"
                   f"volume='if(between(t,2.5,6),exp(-1.3*(t-2.5))*1.0,0.08)':eval=frame")
        parts = [noise("pink", 0.3, 400, 6000), thunder,
                 music(_pluck(_MINOR_LOW[::2], 1.6, decay=1.2, amp=0.10, secs=secs))]
    elif sound == "cloud":
        parts = [noise("brown", 0.35, 120, 900, trem=0.15), music(_pluck(_WARM, 0.9, amp=0.09, secs=secs))]
    elif sound == "partly":
        parts = [noise("brown", 0.18, 150, 800, trem=0.2), music(_pluck(_BRIGHT, 0.6, decay=2.6, amp=0.07, secs=secs))]
    elif sound == "sun":
        parts = [music(_pluck(_BRIGHT, 0.45, decay=3.0, amp=0.08, secs=secs))]
    elif sound == "snow":
        parts = [noise("brown", 0.3, 120, 700, trem=0.12), music(_pluck(_BELLS, 0.8, decay=1.8, amp=0.05, secs=secs))]
    else:  # news: original soft ambient pad
        parts = ["aevalsrc='0.10*sin(2*PI*220*t)+0.07*sin(2*PI*261.63*t)+0.06*sin(2*PI*329.63*t)"
                 f"+0.04*sin(2*PI*110*t)':s=44100:d={secs},tremolo=f=0.5:d=0.4,lowpass=f=1200"]
    gain = {"rain": 6, "storm": 3, "cloud": 5, "partly": 9, "sun": 11, "snow": 7}.get(sound, 0)
    labels = "".join(f"[s{i}]" for i in range(len(parts)))
    fc = ";".join(f"{p}[s{i}]" for i, p in enumerate(parts))
    fc += f";{labels}amix=inputs={len(parts)}:normalize=0,volume={gain}dB,alimiter=limit=0.8,{fade}[a]"
    return fc


MUSIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "music")
# sound -> (file in tools/music, start offset in seconds)
MUSIC = {
    "rain":   ("rain-and-thunder.mp3", 8.0),
    "storm":  ("rain-and-thunder.mp3", 8.0),
    "snow":   ("snowfall.mp3", 36.0),
    "cloud":  ("snowfall.mp3", 3.0),
    "partly": ("snowfall.mp3", 3.0),
    "sun":    ("snowfall.mp3", 3.0),
    "news":   ("breaking-news.mp3", 0.5),
}


def _music_args(sound, secs):
    """ffmpeg input args + filter for a real track, or None if not available."""
    name, start = MUSIC.get(sound, (None, 0))
    path = os.path.join(MUSIC_DIR, name) if name else None
    if not path or not os.path.exists(path):
        return None
    inp = ["-ss", str(start), "-t", str(secs), "-i", path]
    fc = (f"[1:a]aresample=44100,loudnorm=I=-16:TP=-1.5:LRA=11,"
          f"afade=t=in:d=0.6,afade=t=out:st={secs-1.2}:d=1.2[a]")
    return inp, fc


def _hook_frame(bg, hook, tag):
    """Full-screen 1080x1920 BGR frame with the big hook text."""
    from PIL import Image, ImageDraw
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import card as C
    img = Image.fromarray(cv2.cvtColor(bg, cv2.COLOR_BGR2RGB))
    d = ImageDraw.Draw(img)
    d.text((W / 2, 300), "WORLDORA", font=C.font(60, "Black"), fill=C.WHITE, anchor="mm")
    d.rectangle([W / 2 - 60, 345, W / 2 + 60, 352], fill=C.ACCENT)
    for size in (150, 135, 120, 105, 92, 80):
        hf = C.font(size, "Black")
        lines = C.wrap(d, hook, hf, W - 140)
        if len(lines) <= 3:
            break
    lh = int(size * 1.35)
    y = H / 2 - (len(lines) - 1) * lh / 2 + 40
    if tag:
        tf = C.font(54, "Black")
        tw = C.ar_len(d, tag, tf) + 70
        ty = y - lh / 2 - 110
        fill = C.RED if tag == "عاجل" else C.ACCENT
        d.rounded_rectangle([W / 2 - tw / 2, ty - 45, W / 2 + tw / 2, ty + 45], radius=16, fill=fill)
        C.ar(d, (W / 2, ty), tag, tf, C.WHITE if tag == "عاجل" else (6, 10, 22), "mm")
    for line in lines[:4]:
        C.ar(d, (W / 2, y), line, hf, C.WHITE, "mm")
        y += lh
    return cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)


def main(src, out, secs=7.0, sound="news", hook=None, tag=None):
    card = cv2.imread(src)
    ch, cw = card.shape[:2]
    n = int(secs * FPS)

    # background: vertical navy gradient matching the card edges
    top = card[5:15, :, :].mean(axis=(0, 1))
    bot = card[-15:-5, :, :].mean(axis=(0, 1))
    t = np.linspace(0, 1, H)[:, None, None]
    bg = (top * (1 - t) + bot * t).astype(np.uint8)
    bg = np.repeat(bg, W, axis=1)
    y0 = (H - ch) // 2

    # feather the card's top and bottom edges into the background (no visible seam)
    ramp = np.ones(ch, np.float32)
    f = 50
    ramp[:f] = np.linspace(0, 1, f) ** 1.5
    ramp[-f:] = np.linspace(1, 0, f) ** 1.5
    wa = np.repeat(ramp[:, None], cw, axis=1)
    wb = 1.0 - wa

    m = _music_args(sound, secs)
    audio_in, audio_fc = m if m else ([], _audio(sound, secs))
    cmd = ["ffmpeg", "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           *audio_in, "-filter_complex", audio_fc, "-map", "0:v", "-map", "[a]",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    hook_img = _hook_frame(bg, hook, tag) if hook else None
    h_end, x_end = (1.3, 1.6) if hook else (0, 0)

    for i in range(n):
        k = i / (n - 1)
        ts = i / FPS
        z = 1.0 + 0.06 * (k * k * (3 - 2 * k))  # smooth slow zoom
        M = cv2.getRotationMatrix2D((cw / 2, ch / 2), 0, z)
        zc = cv2.warpAffine(card, M, (cw, ch), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        frame = bg.copy()
        frame[y0:y0 + ch] = cv2.blendLinear(zc, bg[y0:y0 + ch], wa, wb)
        # progress bar under the card
        if hook_img is not None and ts < x_end:
            if ts < h_end:
                hz = 1.0 + 0.03 * ts / h_end
                Mh = cv2.getRotationMatrix2D((W / 2, H / 2), 0, hz)
                frame = cv2.warpAffine(hook_img, Mh, (W, H), borderMode=cv2.BORDER_REPLICATE)
            else:
                b = (ts - h_end) / (x_end - h_end)
                frame = cv2.addWeighted(hook_img, 1 - b, frame, b, 0)
        cv2.rectangle(frame, (70, y0 + ch + 60), (70 + int((W - 140) * k), y0 + ch + 68), ACCENT, -1)
        # fade out only: the FIRST frame must be the full card, because
        # Instagram uses it as the grid/cover thumbnail (a fade-in from black
        # made the reels show up as black squares on the profile grid)
        a = min(1.0, (n - 1 - i) / (0.3 * FPS))
        if a < 1:
            frame = cv2.convertScaleAbs(frame, alpha=max(a, 0))
        p.stdin.write(frame.tobytes())
    p.stdin.close()
    if p.wait():
        sys.exit("ffmpeg failed")
    print(out)


if __name__ == "__main__":
    secs, sound, hook, tag = 7.0, "news", None, None
    for a in sys.argv[3:]:
        if a.startswith("--hook="):
            hook = a[7:].strip() or None
            continue
        if a.startswith("--tag="):
            tag = a[6:].strip() or None
            continue
        try:
            secs = float(a)
        except ValueError:
            sound = a
    main(sys.argv[1], sys.argv[2], secs, sound, hook, tag)
