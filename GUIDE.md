# How I stopped my AI from reusing the same footage

A free guide by Giancarlo Peysack. It comes with a small repository: a footage tracker you run from the command line, the file formats it reads, and the rule I give my agent.

## The short version

My videos are edited by AI, from my own footage. For a while every video looked the same. The agent kept cutting the same few seconds of me, in every single video.

It wasn't a bug. It found my best clip and it kept choosing it. That is what you'd do too if you had no memory of the last ten videos.

So I gave it a memory:

1. **A list of every second used.** Which clip, which seconds, which video, which day.
2. **Fresh seconds first.** Before it cuts, it checks the list and takes footage nobody has seen yet.
3. **One place at most twice per video.** Two clips from the same desk and the same camera look like the same shot.
4. **When it runs out, it asks.** It doesn't reuse old clips. It tells me what to film next.

AI is great at finding your best shot. You have to stop it from using it every time.

## 1. Notes on every clip

The agent can't pick well from footage it hasn't looked at. So every clip gets notes once, and they are kept.

The notes split a clip into runs. Each run is a few seconds where the same thing happens:

```
[3.0, 14.0, "typing, eyes on the laptop, steady", "good", ["desk", "front", "typing", "face"], "top third: wall", "desk-front"]
```

In order: start, end, what happens, quality, tags, where text can go without covering me, and the look.

Two fields matter most:

- **Quality.** Only runs marked `good` are offered. Eyes closed, blur, someone walking in: those seconds are marked bad once and never come back.
- **Look.** A place plus a framing. If I film at the same desk with the same camera on two different days, both clips get the same look. On screen they read as one shot, so they count as one.

The format is in `templates/notes.example.json`.

## 2. The used list

Every time a video ships, each shot goes into one file, `used.csv`:

```
clip,in,out,video,date,source
desk_front_01.mov,3.00,6.50,how-i-plan-my-week,2026-11-02,manual
```

That's the whole memory. One row per stretch of a clip used in a video. With it, the agent can answer three questions: which seconds are still fresh, which clips were used recently, and which looks are running out.

You add a row with `footage.py log`, or let your agent add them after every delivery.

## 3. Fresh seconds first

When the agent needs a shot, it doesn't search its memory. It asks the tool:

```
python3 tools/footage.py pick --look desk-front --need 4 --video my-next-video
```

It gets fresh stretches first, longest first. Only if nothing fresh fits does it get used ones, least used first. A stretch another video used in the last 30 days is resting and is not offered at all.

## 4. One place, twice per video

Fresh seconds weren't enough. The agent started taking different seconds from the same spot. Different clip, same desk, same angle. On screen it still looked like the same video.

So a look can appear at most twice in one video. Before a render, the agent writes the shot list into a small JSON file and runs:

```
python3 tools/footage.py check edit.json
```

It fails if a look shows up more than twice, if a stretch was used by another video in the last 30 days, or if a shot has no notes or isn't marked good. A fail means the shots change, not the rule.

## 5. What to film next

This is the part I didn't expect. Once the agent can't reuse, it runs out. That's the point.

```
python3 tools/footage.py film-next
```

It prints a table: each look, how many good seconds are still free, and how many recent videos used it. Low free seconds or many videos means film new takes like it, or find a new place.

When I first ran it, almost every look I had was used up. That table is now my shot list for the next time I film.

Before, I filmed when I felt like it. Now the system tells me which shots it's missing.

## How to start your own

1. **Make a data folder.** `mkdir -p footage/notes`
2. **Write notes for 3 to 5 clips.** Copy `templates/notes.example.json` for each one. Or ask your agent to watch the clip and write them, then check its bad seconds yourself.
3. **Log what you already used.** If you have past videos, add their shots to `footage/used.csv`. Start from `templates/used.example.csv`.
4. **Give your agent the rule.** Paste `templates/CLAUDE_rule.md` into your CLAUDE.md or your agent's instructions.
5. **Run film-next once a week.** Film what it asks for.

## What is in the repository

- `tools/footage.py`: the tracker. `log`, `free`, `pick`, `check`, `film-next`. Python 3.8+, no installs.
- `templates/notes.example.json`: notes for one clip
- `templates/used.example.csv`: the used list
- `templates/CLAUDE_rule.md`: the rule I give my agent
- `example/`: a small made-up data folder to try every command on

Everything is a starting point. Change the looks, tags and limits to your own footage.

*Made by Giancarlo Peysack. MIT licensed.*
