#!/usr/bin/env python3
"""Soak test: run a built game in each level for a while with scripted play,
muted and in the background, and say which runs died, stalled or grew.

    python3 tools/soak.py <build dir with catinthehat_recomp> [--levels 3,4,24]
        [--seconds 75] [--hd <pack dir>] [--out <dir>] [VAR=value ...]

The build dir is a player's builds/56550028 folder (the game is the one the
release's compiler made, beside its own game folder). Every run gets its own
saves and user folder. Writes <out>/<level>.err and a summary table.
"""
import argparse, os, re, shutil, signal, subprocess, sys, time

# Every level on the disc: each world n (3 Plant ... 30 Attic) has a bonus,
# n+2; only some have a second part, n+1 (the disc has no Plant2, Clock2,
# Gramfone2, Bath2 or Washer2: asked for one, the game retries the missing
# file forever on a loading screen). Then the bosses and the secret level.
NO_SECOND_PART = {4, 7, 13, 19, 28}
ALL_LEVELS = [b + i for b in range(3, 31, 3) for i in range(3)
              if b + i not in NO_SECOND_PART] + [33, 34, 35, 36]
MARKERS = re.compile(r"SIGSEGV|SIGBUS|SIGILL|SIGABRT|fault at|\[THROW\]|\[INT3\]|"
                     r"unresolved .*target|Assertion|panic|\[EXIT\]|guest fault|"
                     r"undecoded access|VK_ERROR|device lost", re.I)
SWAPS = re.compile(r"shadow: (\d+) swaps")
REST = re.compile(r"rest of frame ([\d.]+) ms")
NOT_FOUND = re.compile(r"\[FILE\] -> \S+ FAILED \(win32 err=2 ")


def play_steps(seconds):
    """The title's start presses, then a loop of walking, turning and jumping."""
    steps = [f"{t}:start" for t in range(2000, 13000, 2000)]
    cycle = [("lstick_up", 2500), ("a", 150), ("lstick_right", 1200), ("lstick_up", 1800),
             ("a", 150), ("x", 150), ("lstick_left", 1500), ("lstick_down", 1500),
             ("b", 150), ("lstick_up", 2000), ("a", 150), ("rstick_left", 800)]
    t, i = 17000, 0
    while t < seconds * 1000:
        key, hold = cycle[i % len(cycle)]
        steps.append(f"{t}:{key}:{hold}")
        t += hold + 250
        i += 1
    return ",".join(steps)


def rss_mb(pid):
    r = subprocess.run(["ps", "-o", "rss=", "-p", str(pid)], capture_output=True, text=True)
    try:
        return int(r.stdout.strip()) / 1024
    except ValueError:
        return None


def run_level(exe, level, seconds, out, extra):
    work = os.path.join(out, f"L{level}")
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(os.path.join(work, "saves"))
    os.makedirs(os.path.join(work, "user"))
    env = dict(os.environ)
    env.update({
        "RECOMP_MUTE": "1", "RECOMP_WINDOW_BACKGROUND": "1",
        "RECOMP_SAVE_DIR": os.path.join(work, "saves"),
        "RECOMP_USER_DIR": os.path.join(work, "user"),
        "RECOMP_INPUT_SEQ": play_steps(seconds),
        "RECOMP_XMV_SKIP": "vug, universal, dreamworks, magenta, intro1, teaser",
        "CITH_BOOT_LEVEL": str(level),
    })
    env.update(extra)
    err_path = os.path.join(out, f"L{level}.err")
    with open(err_path, "w") as err:
        p = subprocess.Popen([exe], stdout=err, stderr=subprocess.STDOUT, env=env,
                             cwd=os.path.dirname(exe))
        start, samples, died = time.time(), [], None
        while time.time() - start < seconds:
            time.sleep(2)
            if p.poll() is not None:
                died = p.returncode
                break
            m = rss_mb(p.pid)
            if m:
                samples.append((time.time() - start, m))
        if died is None:
            p.send_signal(signal.SIGTERM)
            try:
                p.wait(10)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
    with open(os.path.join(out, f"L{level}.mem"), "w") as f:
        f.writelines(f"{t:.0f} {m:.0f}\n" for t, m in samples)   # seconds, MB
    text = open(err_path, errors="replace").read()
    swaps = [int(x) for x in SWAPS.findall(text)]
    rest = [float(x) for x in REST.findall(text)]
    marks = sorted({m.group(0) for m in MARKERS.finditer(text)})
    # A file the game keeps asking for and never gets: a loading screen that
    # never ends still swaps, so the swap count alone calls it fine.
    missing = len(NOT_FOUND.findall(text))
    if missing > 1000:
        marks.append(f"missing-file-retried-{missing}x")
    # In the level from ~20 s; memory growth is measured from there.
    lvl = [m for t, m in samples if t >= 25]
    return {
        "level": level, "died": died, "elapsed": round(time.time() - start),
        "swaps": swaps[-1] if swaps else 0,
        "stalled": len(swaps) >= 3 and swaps[-1] == swaps[-3],
        "worst_rest_ms": max(rest) if rest else None,
        "peak_mb": round(max(m for _, m in samples)) if samples else None,
        "growth_mb": round(lvl[-1] - lvl[0]) if len(lvl) >= 2 else None,
        "marks": marks,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("build")
    ap.add_argument("--levels", default=",".join(map(str, ALL_LEVELS)))
    ap.add_argument("--seconds", type=int, default=75)
    ap.add_argument("--hd", help="an HD pack folder (RECOMP_TEX_PACK)")
    ap.add_argument("--out", default=os.path.join(os.environ.get("TMPDIR", "/tmp"), "soak"))
    ap.add_argument("extra", nargs="*", help="VAR=value for every run")
    a = ap.parse_intermixed_args()
    exe = os.path.join(a.build, "catinthehat_recomp")
    extra = dict(kv.split("=", 1) for kv in a.extra)
    if a.hd:
        extra["RECOMP_TEX_PACK"] = a.hd
    os.makedirs(a.out, exist_ok=True)
    rows = []
    for lv in [int(x) for x in a.levels.split(",")]:
        r = run_level(exe, lv, a.seconds, a.out, extra)
        rows.append(r)
        bad = r["died"] is not None or r["stalled"] or r["marks"]
        print(f"L{lv:>2}  {'PROBLEM' if bad else 'ok':7}  died={r['died']}  swaps={r['swaps']}  "
              f"stalled={r['stalled']}  worst-frame={r['worst_rest_ms']}ms  "
              f"peak={r['peak_mb']}MB  growth={r['growth_mb']}MB  {' '.join(r['marks'])}",
              flush=True)
    bad = [r for r in rows if r["died"] is not None or r["stalled"] or r["marks"]]
    print(f"\n{len(rows) - len(bad)} of {len(rows)} runs clean; "
          f"peak memory {max((r['peak_mb'] or 0) for r in rows)} MB")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
