## Footage: never the same few seconds again

Paste this into your project's CLAUDE.md (or your agent's instructions). Change the paths to yours.

My footage notes live in `footage/notes/` (one JSON per clip) and every used stretch is in `footage/used.csv`.
The tool is `python3 tools/footage.py`.

1. **Look before you use.** A clip without notes is not used. Watch it, write its runs (in, out, what happens,
   quality, tags, room for text, look) into `footage/notes/<clip>.json`. Mark bad seconds as bad: eyes closed,
   blur, mouth open, someone walking in.
2. **Pick with the tool, not from memory.** For every shot run `pick --look <look or tag> --need <seconds>
   --video <this video>`. Take a FRESH stretch first. Use a USED one only if no fresh one fits, and take the least used.
3. **One look at most twice per video.** A look is a place plus a framing. Two clips from the same desk and the same
   camera are the same look on screen.
4. **Check before you render.** Write the shot list as `edit.json` and run `check edit.json`. A FAIL means change
   the shots, not the rule.
5. **Log after delivery.** Every shot in the final goes into `used.csv` with `log <clip> <in> <out> <video>`.
6. **When it runs out, ask for footage.** If `pick` finds nothing, do not reuse a resting clip and do not stretch a
   bad one. Run `film-next` and tell me which looks to film, with how many seconds you need.
