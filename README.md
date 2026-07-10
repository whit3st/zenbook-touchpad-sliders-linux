# zenbook-touchpad-sliders-linux

Make the **painted edge sliders** on an ASUS Zenbook touchpad actually work on Linux —
volume, brightness, and media, from the strips printed along the trackpad edges.

On Windows, ASUS's driver interprets those strips. On Linux the touchpad binds to the
generic `hid-multitouch` driver, which sees a plain trackpad and sends nothing but finger
coordinates — so the markings are just paint. This is a tiny userspace daemon that rebuilds
the missing behaviour: it watches the touchpad, and **only when a finger starts in an edge
zone** it translates the slide into key events via a `uinput` virtual keyboard.

```
        +--------------- TOP: media  (slide ◀ / ▶ = prev / next) ---------------+  ⟋ corner:
 LEFT   |                                                                       |    pull toward
 volume |                                                                       |    center
 ▲ / ▼  |                        normal touchpad area                           |  RIGHT
 (slide |                     (untouched — cursor as usual)                     |  brightness
  U/D)  |                                                                       |  ▲ / ▼ (U/D)
        +-----------------------------------------------------------------------+
        0,0                                                              4762,0
```

Tested on an **ASUS Zenbook S16 (UM5606)**, touchpad `ASUF1209:00 2808:0219`, Arch Linux + i3.
Other ASUS models with edge sliders should work too after a quick recalibration — see
[Adapting to another model](#adapting-to-another-model).

📖 **Illustrated writeup** (the reverse-engineering story, with a diagram of the pad's coordinate
space): https://claude.ai/code/artifact/4e71f98a-6963-4526-8b55-644a3bf1a07e

---

## How it works

1. Finds the touchpad **by name** (so it survives `event6 → event5` renumbering across reboots).
2. On finger-down, snapshots the start point and classifies which edge zone (if any) it's in.
3. If it's in a zone, `EVIOCGRAB`s the touchpad **for that one touch** so the cursor can't jump,
   translates the slide into key presses, and releases the grab on finger-up.
4. A touch that starts anywhere in the middle is never grabbed — your touchpad behaves normally.
5. The emitted keys (`XF86AudioRaiseVolume`, `XF86MonBrightnessUp`, …) are handled by **your
   window manager's bindings**, running as your user — which is why volume works even though the
   daemon itself is root (a root process can't reach your PipeWire/PulseAudio session).

No dependencies beyond Python 3 (standard library only).

### Default zone map

| Zone   | Activates when          | Gesture            | Emits                          | Mode        |
|--------|-------------------------|--------------------|--------------------------------|-------------|
| Left   | `x < 300`               | slide up / down    | `VOLUMEUP` / `VOLUMEDOWN`       | continuous  |
| Right  | `x > 4462`              | slide up / down    | `BRIGHTNESSUP` / `BRIGHTNESSDOWN` | continuous |
| Top    | `y < 300`               | slide right / left | `NEXTSONG` / `PREVIOUSSONG`     | one-shot    |
| Corner | `x > 4462` and `y < 300`| pull inward        | `PROG1`                        | one-shot    |

Pad coordinate space is `X 0..4762, Y 0..3099` (Y grows downward). Continuous zones emit one key
per `STEP` (100) units of travel; one-shot zones fire once past `TRIG` (250) units.

---

## Install

```bash
git clone https://github.com/whit3st/zenbook-touchpad-sliders-linux
cd zenbook-touchpad-sliders-linux
sudo ./install.sh
```

The installer copies `asus-edge` to `/usr/local/bin`, installs the systemd unit, ensures the
`uinput` module loads at boot, and enables + starts the service.

Check it:

```bash
systemctl status asus-edge
journalctl -u asus-edge -f      # shows: touch @ (x,y) -> left / -> emit VOLUMEUP
```

### Try before you install

The daemon has a `--dry` mode that grabs nothing and emits no keys — it only prints how it
classifies each touch, so you can confirm the zones are right first:

```bash
sudo python3 asus-edge --dry
```

---

## Make the keys do something

The daemon only **emits** keys; your WM/DE decides what they do. On most setups volume and
brightness already work. If not, bind them.

**i3** (`~/.config/i3/config`):

```
bindsym XF86AudioRaiseVolume  exec --no-startup-id pactl set-sink-volume @DEFAULT_SINK@ +5%
bindsym XF86AudioLowerVolume  exec --no-startup-id pactl set-sink-volume @DEFAULT_SINK@ -5%
bindsym XF86MonBrightnessUp   exec --no-startup-id brightnessctl set +5%
bindsym XF86MonBrightnessDown exec --no-startup-id brightnessctl set 5%-

# media (needs playerctl):
bindsym XF86AudioNext exec --no-startup-id playerctl next
bindsym XF86AudioPrev exec --no-startup-id playerctl previous

# the corner zone emits PROG1 — bind it to anything:
bindsym XF86Prog1 exec --no-startup-id <your-command>
```

GNOME/KDE typically handle the audio/brightness keys out of the box.

---

## Configuration

All knobs are constants at the top of `asus-edge`:

| Constant          | Default | What it does                                             |
|-------------------|---------|----------------------------------------------------------|
| `STEP`            | `100`   | continuous zones: units of travel per keypress (lower = finer) |
| `TRIG`            | `250`   | one-shot zones: travel needed to fire                    |
| `EDGE_X` / `EDGE_Y` | `300` | how wide the edge activation band is                     |
| `K_*`             | keycodes | which key each zone emits (see `linux/input-event-codes.h`) |

After editing, reinstall and restart:

```bash
sudo install -m755 asus-edge /usr/local/bin/asus-edge && sudo systemctl restart asus-edge
```

---

## Adapting to another model

Different ASUS touchpads have different coordinate extents and zone layouts. Two small tools
recreate the calibration:

- **`tools/sniff.py`** — watches every input device and decodes events. Run it, slide the
  painted zones, and confirm they emit *only* coordinates (if yours emits real keycodes, you may
  not need this project at all).
- **`tools/zonemap.py`** — prints the **start point + direction + bounding box** of each stroke.
  Slide each zone once; use the numbers to set `XMAX`, `YMAX`, `EDGE_*`, and the zone rules in
  `asus-edge`.

```bash
sudo python3 tools/sniff.py       # what do the zones emit?
sudo python3 tools/zonemap.py     # where are the zones, in pad coordinates?
```

Both need `sudo` (they read `/dev/input/event*`). PRs adding other confirmed models welcome.

---

## Uninstall

```bash
sudo systemctl disable --now asus-edge
sudo rm /usr/local/bin/asus-edge /etc/systemd/system/asus-edge.service /etc/modules-load.d/uinput.conf
sudo systemctl daemon-reload
```

---

## Caveats

- Runs as root (needs raw touchpad access + uinput). Small, stdlib-only, ~5 MB resident.
- Works under X / Wayland, not the bare console.
- Emitted keys need a handler; without a WM/DE binding they do nothing.
- If a proper `hid-asus` kernel quirk ever lands for your pad, prefer it — a kernel driver beats
  a userspace daemon.

## Disclaimer

This pokes at raw input devices and runs a small root daemon. It works great on my machine — but
you run it **entirely at your own risk**. Neither the author nor Claude is responsible for any
screw-ups: a misbehaving touchpad, a wedged input device, a bad config, or anything else it might
do on your particular setup. If something breaks, the worst case is `sudo systemctl disable --now
asus-edge` and you're back to a plain touchpad. See the MIT no-warranty clause in [LICENSE](LICENSE).

## Credits

Reverse-engineered and built with **[Claude](https://claude.ai/code)** (Anthropic's Claude Code) —
from sniffing the raw event stream, to mapping the zones, to writing the daemon and this repo.

## License

MIT — see [LICENSE](LICENSE).
