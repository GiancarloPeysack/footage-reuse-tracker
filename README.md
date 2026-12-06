# footage-reuse-tracker

A small tool that stops an AI editor from using the same few seconds of your footage in every video. It keeps a list of every second used, picks fresh seconds first, allows one place at most twice per video, and tells you what to film next when the good footage runs out. Made by Giancarlo Peysack, free to use under the MIT license.

The guide, [How I stopped my AI from reusing the same footage](GUIDE.md), explains the ideas. This repository is the starting point.

## What is inside

```
tools/
  footage.py              log, free, pick, check, film-next (Python 3.8+, standard library only)
templates/
  notes.example.json      notes for one clip: runs of [in, out, what, quality, tags, room, look]
  used.example.csv        the used list: clip,in,out,video,date,source
  CLAUDE_rule.md          the rule to paste into your agent's instructions
example/
  notes/                  made-up notes for four clips
  used.csv                made-up used list
  edit.json               an edit plan that fails the check, to see why
```

## Try it on the example

```
python3 tools/footage.py --data example --today 2026-12-06 free desk_front_01.mov
python3 tools/footage.py --data example --today 2026-12-06 pick --look desk-front --need 4 --video my-next-video
python3 tools/footage.py --data example --today 2026-12-06 check example/edit.json
python3 tools/footage.py --data example --today 2026-12-06 film-next
```

`--today` only makes the example dates line up. Leave it out on your own data. `log` writes to the used list, so try it on a copy.

## Quick start

1. **Make a data folder**: `mkdir -p footage/notes` (or point `--data` or `FOOTAGE_DIR` somewhere else).
2. **Notes**: copy `templates/notes.example.json` to `footage/notes/<clip>.json` for each clip and fill in the runs. Only runs whose quality starts with `good` are ever offered.
3. **Used list**: copy `templates/used.example.csv` to `footage/used.csv`, delete the example rows, add your past videos' shots.
4. **The rule**: paste `templates/CLAUDE_rule.md` into your CLAUDE.md.
5. **Every video**: `pick` for each shot, `check edit.json` before the render, `log` each shot after delivery.
6. **Every week**: `film-next`, then film what it asks for.

## Commands

| command | what it does |
|---|---|
| `log <clip> <in> <out> <video> [--date] [--source]` | adds a used stretch to used.csv |
| `free <clip> [--min 2]` | good stretches of a clip that no video used yet |
| `pick --look <look or tag> --need 4 [--video] [--days 30]` | fresh stretches first, then the least used; skips stretches another video used in the last `--days` days |
| `check <edit.json> [--days 30] [--max-look 2]` | fails if a look appears more than twice, a stretch was used by another video recently, or a shot has no good notes. Exit code 1 on fail |
| `film-next [--low 20] [--busy 5] [--out FILE]` | per look: free seconds, good seconds, recent videos. Under `--low` free seconds or `--busy` videos = film more |

## Limits

- The tool doesn't watch video. The notes are written by you or your agent. They're only as good as the looking behind them.
- Times are seconds in the original clip. If you trim or re-export a clip, its notes and used rows need the new times.
- Looks are just names. Two clips only count as the same place if you give them the same look.

## License

MIT, see `LICENSE`.
