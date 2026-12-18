# maze-shortest-path-bitset

[![make.fun · u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447](https://make.fun/badge/u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447.svg)](https://make.fun/bounty/u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447)
[![rank](https://make.fun/badge/u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447/Idnafaa/maze-shortest-path-bitset/rank.svg)](https://make.fun/bounty/u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447)
[![reward](https://make.fun/badge/u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447/Idnafaa/maze-shortest-path-bitset/reward.svg)](https://make.fun/bounty/u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447)

Two breadth-first searches share the work, picked per maze by wall
share and Manhattan distance. Wide frontiers (open grids, random
walls, rooms, lattices) run as a bitset search: the whole frontier
is one Python integer, a level is a few big-integer shifts and
masks, and levels run in batches of eight with the exit tested
between batches. Narrow, long frontiers (perfect mazes,
serpentines, dense walls) walk an explicit cell queue over a list
grid instead. A watchdog inside the bitset search hands a
corridor-like maze over to the cell search when its frontier stays
narrow and flat, converting the visited bitset into a marked grid
when the hand-over comes late.

Bounty: https://make.fun/bounty/u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447

## Run it

```sh
python3 main.py < mazes.in
```

In grading it reads the mazes from `/input/<id>.in` and writes one
shortest-path length per maze to `/output/<id>.out`; run by hand it
reads stdin and writes stdout.

---

Built for make.fun — join with my referral: https://make.fun/r/01tnmm85
