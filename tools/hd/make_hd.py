#!/usr/bin/env python3
"""Make the HD texture pack on this Mac from the player's own disc files.

  make_hd.py GAME_DATA_DIR PACK_DIR [--pass fast|quality|both] [--duty 1.0]
             [--limit N] [--pause-file PATH] [--pause-while NAME] [--work DIR]

Reads every texture bundle (.BLT) and full-screen picture (.R24) in the game's
data folder, without running the game, and writes PACK_DIR/<key>.png for each
texture worth replacing. The runtime loads PACK_DIR with RECOMP_TEX_PACK.

Two passes over the same list, in the order a player meets the levels:

  fast     every texture with the light model (about 4 s per megapixel on an
           M5 Pro: the whole game in about ten minutes). After it, all of the
           game is HD.
  quality  the same textures again with the models the port's own pack was
           made with (about 35 s per megapixel), each replacing its fast
           version when done.

Nothing here is the game's art until it runs: the result is made from the
player's disc and stays on their Mac.

Resumable: a texture whose file exists is skipped by the fast pass, and
PACK_DIR/quality.done lists what the quality pass has replaced. A file is
written beside its place and renamed, so a stop never leaves half a picture.
While --pause-file exists, or a program named --pause-while is running (the
game: the pack is made around play, never during it), the work waits.

One at a time: PACK_DIR/make_hd.lock holds the running one's process id, and a
second start leaves at once. PACK_DIR/status.json is what the launcher reads:
  {"state":"fast|quality|paused|done|error","done":n,"total":N,"level":"Clock",
   "fast_done":true,"eta":<seconds left in this pass>,"updated":<unix time>}

Progress goes to stdout as one JSON object a line:
  {"event":"plan","textures":N,"megapixels":M}
  {"event":"progress","pass":"fast","done":n,"total":N,"level":"Clock","key":"..."}
  {"event":"done","pass":"fast","seconds":S}
"""
import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
# In the project the tools sit in two folders; in the HD kit, beside this file.
for d in (HERE, os.path.join(ROOT, "tools", "upscale"), os.path.join(ROOT, "hd-pack", "runtime-tools")):
    if os.path.isdir(d):
        sys.path.insert(0, d)

import blt_keys  # noqa: E402
from pngio import write_png  # noqa: E402

FAST_MODEL = "pbrify-rplksrd-v3"
QUALITY_PLAN = {
    "fullscreen": "ultrasharp-v2",
    "world-tile": "pbrify-v4",
    "atlas": "pbrify-v4",
    "cutout": "pbrify-v4",
    "font-ui": "pbrify-rplksrd-v3",
    "tiny": "pbrify-rplksrd-v3",
}
SKIP = {"particle", "flat"}

# The order a new player reaches them: the menus and the house, then the
# levels as the house opens them (the game's own level table), a level's
# second part and bonus after it.
LEVEL_ORDER = ["global", "frontend", "hub", "plant", "clock", "fridge", "gramfone", "gram",
               "chemset", "bath", "engine", "boiler", "washer", "attic", "boss1", "boss2",
               "boss3", "secret", "complete", "demo", "extra"]


def level_of(src):
    """'.../Data1/Clock.inf:CLOCK.BLT' -> ('Clock', rank)."""
    name = os.path.splitext(os.path.basename(src.split(":")[0]))[0]
    low = name.lower()
    for rank, lv in enumerate(LEVEL_ORDER):
        if low.startswith(lv):
            return name, (rank, low)
    return name, (len(LEVEL_ORDER), low)


def say(**kw):
    print(json.dumps(kw), flush=True)


STATUS = {"path": "", "last": {}}


def status(**kw):
    """Keeps status.json current; fields given replace the ones before."""
    if not STATUS["path"]:
        return
    STATUS["last"].update(kw)
    STATUS["last"]["updated"] = int(time.time())
    tmp = STATUS["path"] + ".part"
    with open(tmp, "w") as f:
        json.dump(STATUS["last"], f)
    os.replace(tmp, STATUS["path"])


def running(name):
    if not name:
        return False
    return subprocess.run(["/usr/bin/pgrep", "-x", name], stdout=subprocess.DEVNULL).returncode == 0


def wait_while_paused(path, proc):
    told = False
    while (path and os.path.exists(path)) or running(proc):
        if not told:
            say(event="paused")
            was = STATUS["last"].get("state")
            status(state="paused")
            told = True
        time.sleep(3.0)
    if told:
        say(event="resumed")
        status(state=was)


def take_lock(pack_dir):
    """False if another make_hd is at work on this pack."""
    lock = os.path.join(pack_dir, "make_hd.lock")
    try:
        pid = int(open(lock).read().strip())
        os.kill(pid, 0)
        if pid != os.getpid():
            return False
    except (OSError, ValueError):
        pass
    with open(lock, "w") as f:
        f.write(str(os.getpid()))
    return True


def gather(data_dir, work):
    """Every distinct texture, first place it is met, as a source PNG in work."""
    os.makedirs(work, exist_ok=True)
    seen = {}
    for r in blt_keys.textures([data_dir]):
        k = r["key"]
        if not k or k in seen:
            continue
        level, rank = level_of(r["src"])
        seen[k] = dict(key=k, level=level, rank=rank, name=r["name"], src=r["src"], w=r["w"], h=r["h"])
        png = os.path.join(work, k + ".png")
        if not os.path.exists(png):
            tmp = png + ".part"
            write_png(tmp, blt_keys.rgba_of(r["fmt"], r["w"], r["h"], r["level0"], r["palette"]))
            os.replace(tmp, png)
    return sorted(seen.values(), key=lambda t: t["rank"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data_dir")
    ap.add_argument("pack_dir")
    ap.add_argument("--pass", dest="which", choices=["fast", "quality", "both"], default="both")
    ap.add_argument("--duty", type=float, default=1.0)
    ap.add_argument("--limit", type=int, default=0, help="only the first N textures (for a test)")
    ap.add_argument("--pause-file", default="")
    ap.add_argument("--pause-while", default="", help="wait while a program of this name runs")
    ap.add_argument("--work", default="")
    a = ap.parse_args()

    work = a.work or os.path.join(a.pack_dir, ".source")
    os.makedirs(a.pack_dir, exist_ok=True)
    if not take_lock(a.pack_dir):
        say(event="busy")
        return
    STATUS["path"] = os.path.join(a.pack_dir, "status.json")
    status(state="reading", done=0, total=0, level="", fast_done=False)
    say(event="reading")
    texs = gather(a.data_dir, work)

    # Classing needs the pictures and numpy/torch: imported after the read so
    # "reading" is said at once.
    import classify
    from upscale import Upscaler, process

    names = {t["key"]: (t["name"], t["src"]) for t in texs}
    jobs = []
    for t in texs:
        c = classify.classify(t["key"], os.path.join(work, t["key"] + ".png"), names)["cls"]
        if c in SKIP:
            continue
        t["cls"] = c
        jobs.append(t)
    if a.limit:
        jobs = jobs[:a.limit]
    mp = sum(t["w"] * t["h"] for t in jobs) / 1e6
    say(event="plan", textures=len(jobs), megapixels=round(mp, 1))

    done_path = os.path.join(a.pack_dir, "quality.done")
    quality_done = set(open(done_path).read().split()) if os.path.exists(done_path) else set()

    def run(which):
        t0 = time.perf_counter()
        todo = []
        for t in jobs:
            dst = os.path.join(a.pack_dir, t["key"] + ".png")
            model = FAST_MODEL if which == "fast" else QUALITY_PLAN[t["cls"]]
            if which == "fast" and (os.path.exists(dst) or t["key"] in quality_done):
                continue
            if which == "quality" and t["key"] in quality_done:
                continue
            # The light model is the quality model for the small classes: the
            # fast pass's picture is already the final one.
            if which == "quality" and model == FAST_MODEL and os.path.exists(dst):
                quality_done.add(t["key"])
                continue
            todo.append((t, model, dst))
        total = len(jobs)
        n = total - len(todo)
        # Time left, by megapixels: what this pass has measured on this Mac
        # once it has done a little, a typical figure before that.
        left = sum(t["w"] * t["h"] for t, _m, _d in todo) / 1e6
        typical = 6.0 if which == "fast" else 30.0          # seconds a megapixel
        worked = mp_done = 0.0
        status(state=which, done=n, total=total, eta=int(left * typical))
        ups = {}
        for t, model, dst in todo:
            wait_while_paused(a.pause_file, a.pause_while)
            up = ups.get(model)
            if up is None:
                ups.clear()                  # one model in memory at a time
                up = ups[model] = Upscaler(model)
            # Keeps the .png ending: the writer picks the format by it.
            tmp = os.path.join(a.pack_dir, ".part-" + t["key"] + ".png")
            b0 = time.perf_counter()
            process(up, os.path.join(work, t["key"] + ".png"), tmp, wrap="auto",
                    alpha_mode="auto", duty=a.duty)
            os.replace(tmp, dst)
            n += 1
            worked += time.perf_counter() - b0
            mp = t["w"] * t["h"] / 1e6
            mp_done += mp
            left -= mp
            rate = worked / mp_done if mp_done > 0.5 else typical
            if which == "quality":
                quality_done.add(t["key"])
                with open(done_path, "a") as f:
                    f.write(t["key"] + "\n")
            say(event="progress", **{"pass": which}, done=n, total=total, level=t["level"],
                key=t["key"])
            status(done=n, total=total, level=t["level"], eta=int(max(left, 0.0) * rate))
        if which == "quality":
            with open(done_path, "w") as f:
                f.write("\n".join(sorted(quality_done)) + "\n")
        say(event="done", **{"pass": which}, seconds=round(time.perf_counter() - t0, 1))
        if which == "fast":
            status(fast_done=True, eta=0)

    if a.which in ("fast", "both"):
        run("fast")
    if a.which in ("quality", "both"):
        run("quality")
        status(state="done")
    try:
        os.remove(os.path.join(a.pack_dir, "make_hd.lock"))
    except OSError:
        pass


if __name__ == "__main__":
    main()
