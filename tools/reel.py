#!/usr/bin/env python3
"""Turn a WORLDORA card (1080x1350 JPG from card.py) into an 8-second
Instagram Reel (1080x1920 MP4, H.264 + soft generated music).

Usage: python3 tools/reel.py card.jpg out.mp4 [seconds]
"""
import subprocess, sys
import cv2
import numpy as np

W, H, FPS = 1080, 1920, 30
ACCENT = (255, 196, 64)  # BGR of the site accent blue


def main(src, out, secs=8.0):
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

    cmd = ["ffmpeg", "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           # soft ambient pad: A minor-ish chord, slow tremolo, low-passed
           "-f", "lavfi", "-t", str(secs), "-i",
           "aevalsrc='0.10*sin(2*PI*220*t)+0.07*sin(2*PI*261.63*t)+0.06*sin(2*PI*329.63*t)"
           "+0.04*sin(2*PI*110*t)':s=44100,tremolo=f=0.5:d=0.4,lowpass=f=1200,"
           f"afade=t=in:d=1,afade=t=out:st={secs-1.2}:d=1.2",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    for i in range(n):
        k = i / (n - 1)
        z = 1.0 + 0.06 * (k * k * (3 - 2 * k))  # smooth slow zoom
        M = cv2.getRotationMatrix2D((cw / 2, ch / 2), 0, z)
        zc = cv2.warpAffine(card, M, (cw, ch), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        frame = bg.copy()
        frame[y0:y0 + ch] = cv2.blendLinear(zc, bg[y0:y0 + ch], wa, wb)
        # progress bar under the card
        cv2.rectangle(frame, (70, y0 + ch + 60), (70 + int((W - 140) * k), y0 + ch + 68), ACCENT, -1)
        # fade in / out
        a = min(1.0, i / (0.4 * FPS), (n - 1 - i) / (0.3 * FPS))
        if a < 1:
            frame = cv2.convertScaleAbs(frame, alpha=max(a, 0))
        p.stdin.write(frame.tobytes())
    p.stdin.close()
    if p.wait():
        sys.exit("ffmpeg failed")
    print(out)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 8.0)
