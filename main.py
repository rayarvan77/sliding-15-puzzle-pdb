"""Exact sliding 15-puzzle solver.

Method: A* search guided by additive (disjoint) pattern databases.
The fifteen tiles are split into three groups of five.  For each group
a table was precomputed offline by 0-1 BFS over the abstract state
(blank position plus the positions of the group's five tiles): moving
a tile of the group costs 1, moving any other tile costs 0.  The table
therefore holds, for every abstract state, the fewest moves of that
group's own tiles needed to bring them home.  Summed over the three
disjoint groups this is an admissible, consistent heuristic: every real
move moves exactly one tile, which belongs to exactly one group, so no
move is counted twice and the sum never overshoots the true optimum.
A* with this bound returns the exact minimum number of moves.

Storage: each table stores only the excess over the group's Manhattan
distance (a small even number), indexed directly by the 24-bit code of
six nibbles (blank, then the five tile positions).  The three tables
are LZMA-compressed and base85-encoded in tables.txt, one line each;
they are unpacked once per run however many boards the file holds.
The running Manhattan distance is maintained incrementally, so the
heuristic of a board is manhattan + excess0 + excess1 + excess2.
"""

import base64
import heapq
import lzma
import os
import sys

GROUPS = ((1, 2, 3, 5, 6), (4, 7, 8, 9, 10), (11, 12, 13, 14, 15))

# Bit offset of each tile's position nibble inside the packed codes:
# group g occupies bits 24g..24g+23, blank at its low nibble, then the
# five tile positions in group order.
OFF = [0] * 16
for _gi, _group in enumerate(GROUPS):
    for _i, _tile in enumerate(_group):
        OFF[_tile] = _gi * 24 + (_i + 1) * 4
MASK = [~(15 << OFF[t]) for t in range(16)]

BLANK_MASK = 15 | (15 << 24) | (15 << 48)
BLANK_MULT = 1 | (1 << 24) | (1 << 48)
GOAL = sum((i + 1) << (4 * i) for i in range(15))

# TRANS[blank] lists (cell, shift of cell, xor factor) for each cell a
# tile can slide from into the blank.  The board is a 64-bit integer of
# sixteen nibbles, nibble i holding the tile at cell i, so sliding the
# tile at `cell` into the blank is state ^ tile * xor_factor.
TRANS = []
for _c in range(16):
    _x, _y = _c & 3, _c >> 2
    _cells = []
    if _x > 0:
        _cells.append(_c - 1)
    if _x < 3:
        _cells.append(_c + 1)
    if _y > 0:
        _cells.append(_c - 4)
    if _y < 3:
        _cells.append(_c + 4)
    TRANS.append([(cell, 4 * cell, (1 << (4 * _c)) | (1 << (4 * cell)))
                  for cell in _cells])

# MD[tile][cell]: Manhattan distance of tile from its goal cell.
MD = [[0] * 16 for _ in range(16)]
for _t in range(1, 16):
    _gx, _gy = (_t - 1) & 3, (_t - 1) >> 2
    for _c in range(16):
        MD[_t][_c] = abs((_c & 3) - _gx) + abs((_c >> 2) - _gy)


def load_tables():
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "tables.txt"), "rb") as fh:
        lines = fh.read().split()
    return [lzma.decompress(base64.b85decode(line)) for line in lines]


def solve(board, tables):
    t0, t1, t2 = tables
    start = 0
    pos = [0] * 16
    for i, tile in enumerate(board):
        start |= tile << (4 * i)
        pos[tile] = i
    codes = pos[0] * BLANK_MULT
    for tile in range(1, 16):
        codes |= pos[tile] << OFF[tile]
    md = sum(MD[tile][pos[tile]] for tile in range(1, 16))
    h0 = md + t0[codes & 0xFFFFFF] + t1[(codes >> 24) & 0xFFFFFF] \
        + t2[codes >> 48]
    # Bucket priority queue keyed by (f, -g): expanding the deepest
    # node of the smallest f first keeps expansions near the minimum,
    # and buckets avoid a heap operation per generated node.  A heap
    # holds only the distinct keys currently present.
    buckets = {}
    key0 = h0 * 128 + 127
    # The Manhattan distance rides in the free high bits of codes
    # (bits 72+), so a queued node is just (state, codes, blank).
    buckets[key0] = [(start, codes | (md << 72), pos[0])]
    keys = [key0]
    best = {start: 0}
    off = OFF
    mask = MASK
    trans = TRANS
    md_table = MD
    while True:
        key = heapq.heappop(keys)
        bucket = buckets.pop(key)
        g = 127 - (key & 127)
        ng = g + 1
        while bucket:
            state, codes, blank = bucket.pop()
            if best.get(state) != g:
                continue
            if state == GOAL:
                return g
            md = codes >> 72
            base_codes = codes & ~BLANK_MASK & ((1 << 72) - 1)
            for cell, shift, xf in trans[blank]:
                tile = (state >> shift) & 15
                nstate = state ^ (tile * xf)
                if best.get(nstate, 99) <= ng:
                    continue
                ncodes = (base_codes & mask[tile]) \
                    | (cell * BLANK_MULT) | (blank << off[tile])
                nmd = md + md_table[tile][blank] - md_table[tile][cell]
                h = nmd + t0[ncodes & 0xFFFFFF] \
                    + t1[(ncodes >> 24) & 0xFFFFFF] + t2[ncodes >> 48]
                best[nstate] = ng
                key = (ng + h) * 128 + (127 - ng)
                nodes = buckets.get(key)
                if nodes is None:
                    buckets[key] = [(nstate, ncodes | (nmd << 72), cell)]
                    heapq.heappush(keys, key)
                else:
                    nodes.append((nstate, ncodes | (nmd << 72), cell))


def main():
    tables = load_tables()
    if os.path.isdir("/input"):
        names = sorted(os.listdir("/input"))
        name = names[0]
        with open(os.path.join("/input", name), "rb") as fh:
            numbers = list(map(int, fh.read().split()))
        answers = [solve(numbers[i:i + 16], tables)
                   for i in range(0, len(numbers), 16)]
        os.makedirs("/output", exist_ok=True)
        out_name = name[:-3] + ".out" if name.endswith(".in") else name + ".out"
        with open(os.path.join("/output", out_name), "w") as fh:
            fh.write("".join("%d\n" % a for a in answers))
    else:
        numbers = list(map(int, sys.stdin.read().split()))
        for i in range(0, len(numbers), 16):
            print(solve(numbers[i:i + 16], tables))


if __name__ == "__main__":
    main()
