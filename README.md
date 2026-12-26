# sliding-15-puzzle-pdb

![make.fun](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012.svg)
![Rank](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/rayarvan77/sliding-15-puzzle-pdb/rank.svg)
![Reward](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/rayarvan77/sliding-15-puzzle-pdb/reward.svg)

An entry for the [make.fun](https://make.fun) bounty "Sliding
15-Puzzle Blitz: Fastest Solver". It reads a file of 4x4 sliding
puzzles from `/input/<id>.in` and writes the exact minimum number of
single-tile slides for each board to `/output/<id>.out`, one per line.

## How it works

Manhattan distance alone is far too weak for boards that need 40-60
moves, so the solver uses additive pattern databases. The fifteen
tiles are split into three disjoint groups of five:
{1, 2, 3, 5, 6}, {4, 7, 8, 9, 10} and {11, 12, 13, 14, 15}. For each
group, a table was precomputed offline by 0-1 BFS over the abstract
state made of the blank position plus the group's five tile
positions: sliding a tile of the group costs 1, sliding any other
tile costs 0. The table therefore gives the fewest moves of that
group's own tiles that bring them home, whatever the other tiles do.

Because the groups share no tile, every real move is charged to
exactly one group, so the three table values sum to an admissible,
consistent lower bound on the moves still needed. A* search guided by
that bound proves each answer optimal: it only stops when the solved
board is expanded with the smallest possible f-value.

Each table stores only its excess over the group's Manhattan
distance, indexed directly by the 24-bit code of six nibbles (blank,
then the five tile positions), so a heuristic lookup is three array
reads plus the running Manhattan distance, which is maintained
incrementally as tiles slide. The tables are LZMA-compressed and
base85-encoded in `tables.txt` (one line per group) and unpacked once
per run.

The priority queue is a bucket queue keyed by (f, -g): among nodes
with the smallest f, the deepest is expanded first, which keeps the
number of expansions close to the minimum, while buckets avoid a heap
operation for every generated node. Boards, group codes and the
Manhattan distance are packed into plain integers, so generating a
neighbour is a handful of shifts, xors and table reads.

## Run it

`python3 main.py` reads the single file in `/input` and writes the
answers to `/output`. With no `/input` directory it reads boards from
standard input and prints one answer per line, which is handy for
trying the brief's example by hand.
