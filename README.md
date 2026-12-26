# Sliding 15-Puzzle Blitz — Fastest Exact Solver

![make.fun](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012.svg)
![Rank](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/rayarvan77/sliding-15-puzzle-pdb/rank.svg)
![Reward](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/rayarvan77/sliding-15-puzzle-pdb/reward.svg)

An entry for the sliding 15-puzzle blitz bounty on [make.fun](https://make.fun):
given up to 14 scrambled boards, report the exact optimal number of moves
for each one, as fast as possible.

## How it works

The solver is A* search driven by **additive pattern databases**:

- The fifteen tiles are partitioned into three disjoint groups of five:
  `(1, 2, 3, 5, 6)`, `(4, 7, 8, 9, 10)` and `(11, 12, 13, 14, 15)`.
- For each group, a table was precomputed offline with a 0-1 BFS over the
  abstract state consisting of the blank cell plus the five group-tile
  cells (six nibbles, so the table is indexed directly by a 24-bit code).
  Sliding a group tile costs 1; sliding any other tile is free. The table
  stores how many group-tile moves are needed beyond the group's Manhattan
  distance.
- Because the groups never share a tile, summing the three stored extras
  and the board's full Manhattan distance gives an admissible and
  consistent heuristic. A* therefore proves the true optimum while
  expanding only a small fraction of the nodes a Manhattan-only search
  would touch.
- The three 16 MiB tables ship compressed in `tables.txt` (base85-encoded
  LZMA, one group per line) and are unpacked once at startup using only
  the Python standard library.
- Inside the search, the board is a single 64-bit integer (one nibble per
  cell), the three group codes and the Manhattan distance are updated
  incrementally per move, and the open list is a bucket queue keyed by
  `(f, -g)` so the deepest node of the smallest `f` expands first.

## Running it

With an `/input` directory present, the program reads the single
`<id>.in` file there (boards back to back, 16 integers each, `0` is the
blank, goal `1..15, 0` row-major) and writes one optimal move count per
line to `/output/<id>.out`:

```sh
python3 main.py
```

For local testing, feed boards on stdin instead:

```sh
python3 main.py < boards.txt
```

Requires Python 3.13 (standard library only) and `tables.txt` next to
`main.py`.
