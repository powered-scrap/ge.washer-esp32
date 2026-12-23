# How to use it

Once it's wired and flashed (see [WIRING.md](WIRING.md) and the [README](../README.md)), the
ESP32 board runs every wash by itself. You drive it from a web page on your phone or computer,
on your home network.

> **The lid switch matters.** Opening the lid stops the motor at once, spin or agitate,
> and it runs again once the lid is shut. The basket still coasts for a while after the
> motor stops: wait for it to stop before reaching in. If the page ever shows
> *Lid OPEN* while the lid is shut, the motor won't run. Check the two lid wires.

## 1. Where to go

| What | Address | Notes |
|---|---|---|
| **Washer page on the board** | `http://washer.local/washer`, or `http://<board-IP>/washer` | Always available. The login is `web_user` / `web_password` from your `firmware/secrets.yaml`. |
| Recorder page (optional) | `http://<recorder-computer-IP>:8790/` | Same controls plus a full history of every wash and event. Only if you run `monitor/washmon.py` (section 9). |
| ESPHome's plain page | `http://<board-IP>/` | The raw list of every sensor and setting. Not needed for normal use. |
| Command line | `washerctl` | See section 8. |

If `washer.local` doesn't open on your phone, use the board's IP address (it's in your
router's list of devices), and reserve that address for the board in the router.
Bookmark the page.

## 2. Before every wash

1. Load the clothes and add detergent. **Shut the lid.**
2. Turn the washer's **load-size knob** to suit the load (Small / Medium / Large).
3. On the page, under **Settings → Load size knob**, pick the **same** size. The board can't
   see the knob. It uses this setting only for its records, its time estimates and
   learning the fill limits.
4. Leave the washer's **temperature knob on WARM**. Water temperature is set on the page.
5. Check the water settings on the page (section 5). They are kept until you change them.

## 3. Programs (the buttons)

Each start button shows how long it should take. The estimate is worked out from your own
past washes, so it gets more accurate with use. It asks you to confirm before it starts.

| Button | Wash | Spin between | Rinse | Final spin | On the prototype |
|---|---|---|---|---|---|
| **▶ Normal wash** | 7 min | 3 min | 7 min | 7 min | about 33 min |
| **Heavy duty** | 14 min | 5 min | 6 min | 8 min | about 42 min |
| **Custom wash** | the times you type in its row of the **Programs** table | | | | depends |
| **Rinse only** | – | – | Custom rinse time | Custom final spin | |
| **Spin / empty** | – | – | – | Custom final spin | about 6 min |

- Normal and Heavy duty times are fixed in the firmware. Pressing them never changes your
  Custom times. To change them, edit `normal_*` / `heavy_*` at the top of `washer.yaml`.
- Water temperatures, **Double rinse** and the **spray rinse** apply to every program.
- Double rinse adds a spin, a fill, a rinse and a drain: roughly 11–16 minutes.
- **Spin / empty** is the button to use whenever there's water in the tub and you want it out
  (after a stop, a fault or a power cut).
- The prototype filled in about 3 minutes (warm) and 4 minutes (cold). Your water pressure
  will differ; the estimates adjust after a wash or two.

### What a full wash does, in order

1. **Fill** until the level switch says full (wash water temperature).
2. **Wash**: agitate.
3. **Drain**: the pump runs until the water is out (about 1 minute).
4. **Spin between**: spin with the pump on. With **Spray rinse** on, short bursts of water
   spray the clothes during this spin.
5. **Rinse fill** (rinse water temperature), **rinse** agitate, **drain**.
6. **Double rinse** only if it's turned on: another spin, rinse fill, rinse and drain.
7. **Final spin**, pump on.

Rinse only starts at step 5. Spin / empty does a drain, then the final spin.

## 4. While it runs

- **Time left**: a big countdown at the top of the page, with the program name and the
  finish time.
- **Now**: the current stage, how long it has run, and how long it has left.
- **This wash**: the timeline of all stages. Done stages are ticked, and later ones show
  their estimate.
- **Water**: tub level (Full / Below full) and the **lid** (shut / OPEN). During a fill there
  is a fill timer and its safety limit; the bar turns red near the limit.
- **Relays**: what's on right now: hot valve, cold valve, pump, motor, direction (agitate /
  SPIN) and spray.

**Opening the lid** during agitate or spin stops the motor. A yellow bar says *Lid open:
the motor is held*. The stage timer counts motor time only, so the wash isn't cut short.
Shut the lid and it carries on. Fills and drains go on with the lid open.

**⏸ Pause** turns everything off at once (valves, pump, motor). **▶ Resume** carries on
where it stopped. Paused time doesn't count toward the stage or the fill limit, and the
countdown freezes and says PAUSED.

**■ Stop** turns everything off and ends the wash. Water stays in the tub: press
**Spin / empty** to get it out.

You can change settings during a wash. A new Custom time takes effect from the next stage.

## 5. Settings (kept on the board across restarts and power cuts)

**Programs table**: the page shows all five programs and how long each takes. Only the **Custom wash** row can be edited; Normal wash and Heavy duty are fixed, and Rinse only and Spin / empty use Custom's rinse and final-spin times.

**Custom wash times:**

| Setting | What it does | Default |
|---|---|---|
| Wash (min) | Wash agitate time | 8 |
| Spin between (min) | Spin after the wash drain (and between rinses) | 2 |
| Rinse (min) | Rinse agitate time | 3 |
| Final spin (min) | Last spin | 7 |

Times are rounded to half minutes.

**Settings** (every program):

| Setting | What it does | Default |
|---|---|---|
| Wash water | Hot, Warm (hot + cold together) or Cold, for the first fill | Warm |
| Rinse water | Temperature for rinse fills | Cold |
| Spray water | Temperature for spray bursts | Cold |
| Double rinse | A second rinse, in every program | Off |
| Load size knob | Must match the knob on the washer (section 2) | Medium |
| Spray rinse | Water bursts during the first spin | On |
| Burst (s) | Length of each burst | 5 |
| Every (s) | Time from one burst to the next | 30 |

Also on the board, but not on the page: the first burst comes 20 s into the spin, there
are no bursts in its last 60 s, and none in the final spin.

## 6. History

- **Board page → History**: the last 40 washes, kept in the board's flash. Each one shows
  its program, start and end, how it ended, time per stage, fill and drain times, and pump
  time. Below the list are your typical fill and stage times.
- **Recorder page → History** (optional recorder): every wash ever, with every event (each
  relay switch, level change, lid open or close, spray burst, button press, fault, board
  restart), fill times by water temperature and knob setting, and how far off the time
  estimates were.

The time estimates come from these records:
- **Fills:** the median of the last 7 fills at the same water temperature, and at the same
  knob setting once there are 3 of those.
- **Drains:** the median of the last 7 drains at the same point in the wash.

## 7. Safety: what the board does on its own

These rules run on the board itself, and still work if Wi-Fi, the recorder or the page is
down. Only reflashing the firmware can change them.

- **Lid open = motor off** (spin and agitate), at once, without waiting for the 1 s
  debounce. A broken lid wire reads as open (fails safe).
- **No flood:**
  - A water valve can't open while the tub reads full.
  - A water valve can't open while the pump is on. The one exception is spray bursts
    during a running spin.
  - Both hold even if someone sends commands straight to the board.
- **Fill limit:** if a fill runs past its limit (10 min for each temperature to start with),
  the valves close, the pump empties the tub and the page shows a **FAULT**. The first time
  a fill completes with **Load size = Large**, the board sets that temperature's limit to that
  fill time + 90 s.
- **Water in a spin:** if the tub ever reads full during a spin, the motor and valves stop,
  the pump keeps going, and the page shows a **FAULT**.
- **Motor direction** never changes while the motor runs. It waits 2 s after the motor stops,
  or 20 s after a spin.
- **The pump never runs during a fill.**
- **Restart = everything off.** If the board restarts (power cut or update), it comes back
  idle with every relay off. A wash that was running is marked "interrupted" and does **not**
  carry on. Use **Spin / empty** if there's water in the tub, then start again.
- **Losing Wi-Fi doesn't stop a running wash.** It finishes on its own.

### If it shows a FAULT

A red bar at the top of the page says what happened.
1. Let any fault drain finish (the pump stops by itself).
2. Check the washer.
3. Press **■ Stop** to clear it, or just start a new wash.

## 8. Command line (`washerctl`)

It runs on any computer with Python 3 on the same network, from the project folder. Set
`WASHER_HOST` to the board's IP if `washer.local` doesn't resolve. It reads the web login from
`firmware/secrets.yaml`.

```
./washerctl status           what it's doing now (phase, level, lid, relays)
./washerctl normal           start Normal wash
./washerctl heavy            start Heavy duty
./washerctl start [warm]     start Custom wash (optionally set the wash water first)
./washerctl rinse            Rinse only
./washerctl spin-only        Spin / empty
./washerctl pause | resume | stop
./washerctl temp cold        set the wash water
./washerctl watch            print the status every 2 s
./washerctl manual drain     off | fill-hot | fill-warm | fill-cold | drain | agitate | spin (stops itself after 10 min)
./washerctl test 1           click one relay for 2 s (1-4, idle only; 4 = motor, needs the lid shut)
./washerctl test dir         click the direction relays for 3 s (motor held off)
./washerctl logs             live board log
./washerctl ota              rebuild and update the board's firmware (refuses unless idle; --force if the board is unreachable)
```

## 9. The optional recorder

`monitor/washmon.py` is one Python file with no extra packages. Run it on an always-on
computer on your network (a Linux box, a Raspberry Pi, a NAS). It keeps the board's live
event stream open and saves everything to `monitor/washer.db` (SQLite). It serves its own
page on port 8790 and answers only the local network.

- Start it by hand: `WASHER_HOST=washer.local python3 monitor/washmon.py`
- As a service that starts at boot: see the comments in `monitor/washmon.service`.
- If the recorder is off, the washer still works and the board keeps its own last 40 washes.
  The recorder just misses whatever happens while it's off.
- The recorder has **no login of its own**. Don't forward its port to the internet.

## 10. Looking after it

- **Board offline?** The top of the page says "connecting…" or "board OFFLINE". Check the
  board has power. If it can't reach your Wi-Fi for about a minute, it opens its own network
  called `washer-setup` (password: `fallback_ap_password` from `secrets.yaml`).
- **Updating the firmware:** only while the washer is idle with every relay off.
  `washerctl ota` checks this and refuses otherwise. Settings and history survive an update.
  - The board's page source is `firmware/ui-esp.html`. After editing it, run
    `python3 firmware/make_ui.py`, then update.
  - The recorder's page is `monitor/ui.html`. After editing it, restart the recorder.
- **Every few months:** open the lid during a spin (empty tub) and check the motor stops.
