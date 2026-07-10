#!/usr/bin/env python3
# Per-stroke bounding-box mapper for the ASUS touchpad edge zones.
# Run: sudo python3 zonemap.py
# Do ONE zone gesture, lift finger -> it prints that stroke's box. Repeat.
import os, struct, fcntl, ctypes

DEV = "/dev/input/event6"          # ASUF1209 Touchpad
FMT = "llHHi"; SZ = struct.calcsize(FMT)
EV_KEY, EV_ABS = 1, 3
BTN_TOUCH = 330
MT_X, MT_Y = 53, 54                # ABS_MT_POSITION_X / _Y
LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "zonemap.log")
logf = open(LOG, "w", buffering=1)
def out(s):
    print(s); logf.write(s + "\n")

# --- query absolute ranges so we can express boxes as % of the pad ---
class AbsInfo(ctypes.Structure):
    _fields_ = [("value", ctypes.c_int32), ("minimum", ctypes.c_int32),
                ("maximum", ctypes.c_int32), ("fuzz", ctypes.c_int32),
                ("flat", ctypes.c_int32), ("resolution", ctypes.c_int32)]
def EVIOCGABS(code):  # _IOR('E', 0x40+code, struct input_absinfo)
    return (2 << 30) | (ctypes.sizeof(AbsInfo) << 16) | (ord('E') << 8) | (0x40 + code)

fd = os.open(DEV, os.O_RDONLY)
def absrange(code):
    a = AbsInfo()
    fcntl.ioctl(fd, EVIOCGABS(code), a)
    return a.minimum, a.maximum
XMIN, XMAX = absrange(MT_X); YMIN, YMAX = absrange(MT_Y)
out(f"Pad range:  X {XMIN}..{XMAX}   Y {YMIN}..{YMAX}")
out("Do ONE zone gesture, lift finger to see its box. Ctrl-C when done.\n")

def pct(v, lo, hi):
    return round(100 * (v - lo) / (hi - lo)) if hi > lo else 0

touching = False
xs = ys = None                  # running min/max
fx = fy = lx = ly = None        # first + last point (anchor + end)
n = 0; stroke = 0
try:
    while True:
        data = os.read(fd, SZ)
        _, _, t, c, v = struct.unpack(FMT, data)
        if t == EV_KEY and c == BTN_TOUCH:
            if v == 1:                      # finger down: start stroke
                touching = True; xs = ys = None
                fx = fy = lx = ly = None; n = 0
            elif v == 0 and touching:       # finger up: report
                touching = False; stroke += 1
                if xs and ys and fx is not None:
                    dx, dy = lx - fx, ly - fy
                    dirn = ("right" if dx > 0 else "left") if abs(dx) > abs(dy) else \
                           ("down" if dy > 0 else "up")     # Y grows downward
                    out(f"stroke {stroke}:  START x={fx} y={fy} "
                        f"({pct(fx,XMIN,XMAX)}%,{pct(fy,YMIN,YMAX)}%)  "
                        f"END x={lx} y={ly}  travel dx={dx:+d} dy={dy:+d} -> {dirn.upper()}  "
                        f"box X[{xs[0]}..{xs[1]}] Y[{ys[0]}..{ys[1]}] pts={n}")
                else:
                    out(f"stroke {stroke}: START x={fx} y={fy} (tap, no movement)")
        elif t == EV_ABS and touching:
            if c == MT_X:
                lx = v; fx = v if fx is None else fx
                xs = (v, v) if xs is None else (min(xs[0], v), max(xs[1], v)); n += 1
            elif c == MT_Y:
                ly = v; fy = v if fy is None else fy
                ys = (v, v) if ys is None else (min(ys[0], v), max(ys[1], v))
except KeyboardInterrupt:
    out("\ndone.")
