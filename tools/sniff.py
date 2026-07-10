#!/usr/bin/env python3
# Watches ALL /dev/input/event* at once and prints decoded events.
# Run: sudo python3 sniff.py
import glob, os, struct, select, ctypes, ctypes.util, fcntl, sys, builtins

LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sniff.log")
_logf = open(LOG, "w", buffering=1)
def print(*a, **k):  # tee to stdout + logfile
    builtins.print(*a, **k)
    k.pop("file", None)
    builtins.print(*a, file=_logf, **k)

# input_event: timeval(16 on 64bit) + u16 type + u16 code + s32 value = 24 bytes
FMT = "llHHi"
SZ = struct.calcsize(FMT)

EV = {0:"SYN",1:"KEY",2:"REL",3:"ABS",4:"MSC"}
# Just the codes we care about; unknown codes print as their number.
KEY = {
    115:"VOLUMEUP", 114:"VOLUMEDOWN", 113:"MUTE",
    224:"BRIGHTNESSDOWN", 225:"BRIGHTNESSUP",
    272:"BTN_LEFT", 273:"BTN_RIGHT", 330:"BTN_TOUCH",
    325:"BTN_TOOL_FINGER", 333:"BTN_TOOL_DOUBLETAP",
    334:"BTN_TOOL_TRIPLETAP", 335:"BTN_TOOL_QUADTAP",
    418:"ZOOMIN", 419:"ZOOMOUT",
}
ABS = {0:"X",1:"Y",47:"MT_SLOT",53:"MT_X",54:"MT_Y",57:"MT_TRK",48:"MT_MAJOR"}

EVIOCGNAME = 0x82004506  # get device name (len 0x200)
def name_of(fd):
    buf = ctypes.create_string_buffer(256)
    try:
        fcntl.ioctl(fd, (0x80000000 | (256<<16) | (0x45<<8) | 0x06), buf)
        return buf.value.decode(errors="replace")
    except Exception:
        return "?"

fds = {}
for path in sorted(glob.glob("/dev/input/event*")):
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
    except PermissionError:
        print("cannot open", path, "(run with sudo)"); continue
    fds[fd] = (os.path.basename(path), name_of(fd))

print("Watching:", ", ".join(f"{b}={n}" for b,n in fds.values()))
print("--- Now slide/tap the MARKED zones. Ctrl-C to stop. ---\n")
try:
    while True:
        r,_,_ = select.select(list(fds), [], [], 1.0)
        for fd in r:
            data = os.read(fd, SZ*64)
            for i in range(0, len(data), SZ):
                _,_,t,c,v = struct.unpack(FMT, data[i:i+SZ])
                if t == 0:  # skip SYN spam
                    continue
                if t == 3 and c not in (0,1,53,54):  # trim noisy multitouch tracking
                    pass
                tn = EV.get(t, f"EV{t}")
                if t == 1:
                    cn = KEY.get(c, f"key{c}")
                    vn = {1:"press",0:"release",2:"repeat"}.get(v,v)
                    print(f"[{fds[fd][0]}:{fds[fd][1]}]  {tn}  {cn}  {vn}")
                elif t == 4:
                    print(f"[{fds[fd][0]}]  MSC  code={c} val={v:#x}")
                elif t == 3:
                    an = ABS.get(c, f"abs{c}")
                    # only show slot/touch-relevant to reduce noise
                    if c in (47,57,48) or c > 40:
                        print(f"[{fds[fd][0]}]  ABS  {an}={v}")
except KeyboardInterrupt:
    print("\nstopped.")
