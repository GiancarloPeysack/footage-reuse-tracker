#!/usr/bin/env python3
"""Footage reuse tracker: which seconds of your footage went into which video, and what to film next.

Python 3.8+, standard library only.

Data folder (default ./footage, or --data DIR, or the FOOTAGE_DIR environment variable):
  used.csv           clip,in,out,video,date,source   one row per stretch of a clip used in a video
  notes/*.json       one file per clip: {"clip": "...", "runs": [[in, out, what, quality, tags, room, look], ...]}
                     quality starting with "good" means usable. look = place + framing id: runs with the same
                     look read as the same shot on screen, even when they come from different clips.

Commands:
  log <clip> <in> <out> <video> [--date YYYY-MM-DD] [--source TEXT]   add a used stretch to used.csv
  free <clip> [--min 2]                                               good seconds of a clip nobody used yet
  pick --look <tag> --need 4 [--video NAME] [--days 30] [--top 5]     fresh seconds first, then least used
  check <edit.json> [--days 30] [--max-look 2]                        fail an edit plan that repeats itself
  film-next [--days 30] [--low 20] [--busy 5] [--out FILE]            looks running out = film new takes

An edit plan for `check` looks like:
  {"video": "my-next-video", "shots": [{"clip": "desk_front_01.mov", "in": 3.0, "out": 6.5}, ...]}
"""
import argparse, csv, datetime, glob, json, os, sys

COLS = ["clip", "in", "out", "video", "date", "source"]


# ---------- files ----------

def paths(a):
    d = a.data or os.environ.get("FOOTAGE_DIR") or "footage"
    return os.path.join(d, "used.csv"), os.path.join(d, "notes")


def load_used(used_path):
    if not os.path.exists(used_path):
        return []
    rows = []
    with open(used_path, newline="") as f:
        for r in csv.DictReader(f):
            r["in"], r["out"] = float(r["in"]), float(r["out"])
            rows.append(r)
    return rows


def load_notes(notes_dir):
    """{clip name: [run, ...]}. A file may hold one clip object or a list of them."""
    clips = {}
    for p in sorted(glob.glob(os.path.join(notes_dir, "*.json"))):
        with open(p) as f:
            data = json.load(f)
        for n in (data if isinstance(data, list) else [data]):
            name = n.get("clip") or os.path.splitext(os.path.basename(p))[0]
            clips[name] = [r for r in n.get("runs", []) if len(r) >= 2]
    return clips


def field(run, i, default=None):
    return run[i] if len(run) > i else default


def is_good(run):
    return str(field(run, 3, "")).lower().startswith("good")


def look_of(run):
    return field(run, 6) or ""


def tags_of(run):
    return set(field(run, 4) or [])


def date_of(row):
    try:
        return datetime.date.fromisoformat(str(row.get("date", ""))[:10])
    except ValueError:
        return None


# ---------- seconds ----------

def overlap(a0, a1, b0, b1):
    return max(0.0, min(a1, b1) - max(a0, b0))


def merge(spans):
    out = []
    for a, b in sorted(spans):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def free_spans(a, b, used_spans):
    """parts of [a, b] not covered by used_spans"""
    out, t = [], a
    for u0, u1 in merge(used_spans):
        if u1 <= t or u0 >= b:
            continue
        if u0 > t:
            out.append((t, u0))
        t = max(t, u1)
    if t < b:
        out.append((t, b))
    return out


def uses(rows, clip, a, b):
    return [r for r in rows if r["clip"] == clip and overlap(a, b, r["in"], r["out"]) > 0]


def recent(rows, days, today):
    return [r for r in rows if date_of(r) and (today - date_of(r)).days <= days]


# ---------- commands ----------

def cmd_log(a):
    used_path, _ = paths(a)
    if a.out <= a.in_:
        sys.exit("out must be after in")
    os.makedirs(os.path.dirname(used_path) or ".", exist_ok=True)
    new = not os.path.exists(used_path)
    with open(used_path, "a", newline="") as f:
        w = csv.DictWriter(f, COLS)
        if new:
            w.writeheader()
        w.writerow({"clip": a.clip, "in": f"{a.in_:.2f}", "out": f"{a.out:.2f}", "video": a.video,
                    "date": a.date or a.today.isoformat(), "source": a.source})
    print(f"logged {a.clip} {a.in_:.2f}-{a.out:.2f} -> {a.video}")


def cmd_free(a):
    used_path, notes_dir = paths(a)
    rows, notes = load_used(used_path), load_notes(notes_dir)
    if a.clip not in notes:
        sys.exit(f"no notes for {a.clip} in {notes_dir}")
    total = 0.0
    for r in notes[a.clip]:
        if not is_good(r):
            continue
        spans = [(u["in"], u["out"]) for u in uses(rows, a.clip, r[0], r[1])]
        for f0, f1 in free_spans(r[0], r[1], spans):
            if f1 - f0 >= a.min:
                total += f1 - f0
                print(f"{f0:7.2f}-{f1:7.2f}  {f1 - f0:5.1f} s  [{look_of(r)}]  {field(r, 2, '')}")
    print(f"free good seconds in {a.clip}: {total:.1f}")


def cmd_pick(a):
    used_path, notes_dir = paths(a)
    rows, notes = load_used(used_path), load_notes(notes_dir)
    recent_rows = [r for r in recent(rows, a.days, a.today) if r["video"] != a.video]
    fresh, reused = [], []
    for clip, runs in notes.items():
        for r in runs:
            if not is_good(r) or (a.look != look_of(r) and a.look not in tags_of(r)):
                continue
            u = uses(rows, clip, r[0], r[1])
            for f0, f1 in free_spans(r[0], r[1], [(x["in"], x["out"]) for x in u]):
                if f1 - f0 >= a.need:
                    fresh.append((f1 - f0, clip, f0, f0 + a.need, look_of(r), field(r, 2, "")))
            if r[1] - r[0] >= a.need:
                if any(uses(recent_rows, clip, r[0], r[1])):
                    continue            # resting: another video used it inside the window
                if u:
                    reused.append((len({x["video"] for x in u}), clip, r[0], r[0] + a.need, look_of(r), field(r, 2, "")))
    fresh.sort(key=lambda x: -x[0])
    reused.sort(key=lambda x: x[0])
    shown = 0
    for _, clip, t0, t1, lk, what in fresh:
        if shown >= a.top:
            break
        print(f"FRESH   {clip} {t0:.2f}-{t1:.2f}  [{lk}]  {what}")
        shown += 1
    for n, clip, t0, t1, lk, what in reused:
        if shown >= a.top:
            break
        print(f"USED x{n} {clip} {t0:.2f}-{t1:.2f}  [{lk}]  {what}")
        shown += 1
    if not shown:
        print(f"nothing for '{a.look}' with {a.need} s that isn't resting. Film new takes (see film-next).")
        sys.exit(1)


def cmd_check(a):
    used_path, notes_dir = paths(a)
    rows, notes = load_used(used_path), load_notes(notes_dir)
    with open(a.edit) as f:
        plan = json.load(f)
    video, shots = plan.get("video", ""), plan.get("shots", [])
    others = [r for r in recent(rows, a.days, a.today) if r["video"] != video]
    fails, looks = [], {}
    for i, s in enumerate(shots, 1):
        clip, t0, t1 = s["clip"], float(s["in"]), float(s["out"])
        run = max(notes.get(clip, []), key=lambda r: overlap(t0, t1, r[0], r[1]), default=None)
        if run is None or overlap(t0, t1, run[0], run[1]) == 0:
            fails.append(f"shot {i}: {clip} {t0}-{t1} has no notes, look at it first")
            continue
        if not is_good(run):
            fails.append(f"shot {i}: {clip} {t0}-{t1} is marked '{field(run, 3, '')}', not good")
        lk = look_of(run) or clip
        looks.setdefault(lk, []).append(i)
        for r in uses(others, clip, t0, t1):
            fails.append(f"shot {i}: {clip} {t0}-{t1} was used by {r['video']} on {r['date']} "
                         f"(within {a.days} days)")
    for lk, idx in looks.items():
        if len(idx) > a.max_look:
            fails.append(f"look '{lk}' appears {len(idx)} times (shots {', '.join(map(str, idx))}), "
                         f"max {a.max_look} per video")
    for f_ in fails:
        print("FAIL  " + f_)
    print(f"{video}: {len(shots)} shots, {len(looks)} looks, {'FAIL' if fails else 'PASS'}")
    sys.exit(1 if fails else 0)


def cmd_film_next(a):
    used_path, notes_dir = paths(a)
    rows, notes = load_used(used_path), load_notes(notes_dir)
    rec = recent(rows, a.days, a.today)
    looks = {}
    for clip, runs in notes.items():
        for r in runs:
            if not is_good(r):
                continue
            L = looks.setdefault(look_of(r) or clip, {"good": 0.0, "free": 0.0, "videos": set(), "what": field(r, 2, "")})
            L["good"] += r[1] - r[0]
            L["free"] += sum(f1 - f0 for f0, f1 in free_spans(r[0], r[1], [(u["in"], u["out"]) for u in uses(rows, clip, r[0], r[1])]))
            L["videos"] |= {u["video"] for u in uses(rec, clip, r[0], r[1])}
    order = sorted(looks.items(), key=lambda kv: (kv[1]["free"], -len(kv[1]["videos"])))
    lines = [f"# What to film next ({a.today.isoformat()})", "",
             f"Good seconds still free per look, and videos that used the look in the last {a.days} days.", "",
             f"| look | free s | good s | videos ({a.days} d) | film? | example |", "|---|---|---|---|---|---|"]
    low = 0
    for k, v in order:
        flag = "yes" if v["free"] < a.low or len(v["videos"]) >= a.busy else ""
        low += bool(flag)
        lines.append(f"| {k} | {v['free']:.0f} | {v['good']:.0f} | {len(v['videos'])} | {flag} | {v['what'][:60]} |")
    lines += ["", f"**Film new takes for {low} of {len(order)} looks.** "
              f"Free good seconds in total: {sum(v['free'] for v in looks.values()):.0f} s."]
    text = "\n".join(lines) + "\n"
    if a.out:
        with open(a.out, "w") as f:
            f.write(text)
    print(text, end="")


def main():
    p = argparse.ArgumentParser(description="Footage reuse tracker")
    p.add_argument("--data", help="folder with used.csv and notes/ (default ./footage or $FOOTAGE_DIR)")
    p.add_argument("--today", type=datetime.date.fromisoformat, default=datetime.date.today(),
                   help="pretend today is this date (YYYY-MM-DD), for testing")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("log", help="add a used stretch to used.csv")
    s.add_argument("clip"); s.add_argument("in_", metavar="in", type=float); s.add_argument("out", type=float)
    s.add_argument("video"); s.add_argument("--date"); s.add_argument("--source", default="manual")
    s.set_defaults(fn=cmd_log)

    s = sub.add_parser("free", help="good seconds of a clip nobody used yet")
    s.add_argument("clip"); s.add_argument("--min", type=float, default=2.0)
    s.set_defaults(fn=cmd_free)

    s = sub.add_parser("pick", help="fresh seconds first, then the least used")
    s.add_argument("--look", required=True, help="a look id or a tag")
    s.add_argument("--need", type=float, default=4.0, help="seconds needed")
    s.add_argument("--video", default="", help="the video you're cutting (its own rows don't count)")
    s.add_argument("--days", type=int, default=30, help="a stretch another video used this recently rests")
    s.add_argument("--top", type=int, default=5)
    s.set_defaults(fn=cmd_pick)

    s = sub.add_parser("check", help="fail an edit plan that repeats itself")
    s.add_argument("edit"); s.add_argument("--days", type=int, default=30)
    s.add_argument("--max-look", type=int, default=2, help="max shots per look in one video")
    s.set_defaults(fn=cmd_check)

    s = sub.add_parser("film-next", help="which looks are running out")
    s.add_argument("--days", type=int, default=30)
    s.add_argument("--low", type=float, default=20, help="under this many free seconds = film more")
    s.add_argument("--busy", type=int, default=5, help="this many recent videos on one look = film more")
    s.add_argument("--out", help="also write the table to this file")
    s.set_defaults(fn=cmd_film_next)

    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
