"""Optimal 15-puzzle solver: A* guided by additive pattern databases.

The fifteen tiles are split into three groups of five.  For each group a
precomputed table (shipped compressed in tables.txt) stores, for every
abstract state made of the blank cell plus the five group-tile cells,
how many extra group-tile moves are needed beyond the group's Manhattan
distance.  Because the groups are disjoint, the three extras plus the
full Manhattan distance form an admissible, consistent heuristic, so A*
returns the exact optimum while expanding far fewer nodes than plain
Manhattan search would.

Input contract: when an /input directory exists, its single <id>.in file
holds 1-14 boards back to back (16 integers each, 0 = blank, goal is
1..15,0 in row-major order) and one answer per line goes to
/output/<id>.out.  Without /input, boards are read from stdin and the
answers printed, which is handy for local testing.
"""

import base64
import heapq
import lzma
import os
import sys

GROUPS = ((1, 2, 3, 5, 6), (4, 7, 8, 9, 10), (11, 12, 13, 14, 15))

# Board packed into one int: nibble i holds the tile sitting on cell i.
GOAL = 0
for _cell in range(15):
    GOAL |= (_cell + 1) << (4 * _cell)

# Neighbour cells of every cell, and Manhattan distance tile -> cell.
NEIGHBORS = []
for _cell in range(16):
    _r, _c = divmod(_cell, 4)
    _ns = []
    if _r > 0:
        _ns.append(_cell - 4)
    if _r < 3:
        _ns.append(_cell + 4)
    if _c > 0:
        _ns.append(_cell - 1)
    if _c < 3:
        _ns.append(_cell + 1)
    NEIGHBORS.append(tuple(_ns))
NEIGHBORS = tuple(NEIGHBORS)

MD = tuple(
    tuple(
        abs(cell // 4 - (tile - 1) // 4) + abs(cell % 4 - (tile - 1) % 4)
        if tile else 0
        for cell in range(16)
    )
    for tile in range(16)
)

# Where each tile's cell nibble lives inside the packed group codes.
# Group g occupies bits 24g..24g+23: blank nibble first, then the five
# tile-cell nibbles in group order.
TILE_SHIFT = [0] * 16
for _g, _group in enumerate(GROUPS):
    for _i, _tile in enumerate(_group):
        TILE_SHIFT[_tile] = 24 * _g + 4 * (_i + 1)
TILE_SHIFT = tuple(TILE_SHIFT)

# The three blank nibbles, one per group code.
BLANK_MASK = 1 | (1 << 24) | (1 << 48)


def load_tables():
    """Unpack the three delta tables stored next to this file."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "tables.txt")
    tables = []
    with open(path, "r") as fh:
        for line in fh:
            line = line.strip()
            if line:
                tables.append(lzma.decompress(base64.b85decode(line)))
    return tables


def solve(board, tables):
    """Return the optimal number of moves for one board (list of 16)."""
    d0, d1, d2 = tables
    packed_board = 0
    codes = 0
    md = 0
    blank = -1
    for cell, tile in enumerate(board):
        packed_board |= tile << (4 * cell)
        if tile == 0:
            blank = cell
        else:
            codes |= cell << TILE_SHIFT[tile]
            md += MD[tile][cell]
    codes |= blank * BLANK_MASK

    if packed_board == GOAL:
        return 0

    h = md + d0[codes & 0xFFFFFF] + d1[(codes >> 24) & 0xFFFFFF] \
        + d2[(codes >> 48) & 0xFFFFFF]

    # Bucket queue keyed by (f, -g): smallest f first, deepest node of
    # that f first.  The heap only holds distinct keys.
    # Node: (board, packed group codes, Manhattan distance, g, blank
    # cell, previous blank cell).  Remembering where the blank came
    # from lets the expansion skip the immediate backtrack move, which
    # can never belong to an optimal solution.
    buckets = {h * 128 + 127: [(packed_board, codes, md, 0, blank, -1)]}
    keys = [h * 128 + 127]
    best_g = {packed_board: 0}
    push_key = heapq.heappush
    pop_key = heapq.heappop
    neighbors = NEIGHBORS
    md_table = MD
    tile_shift = TILE_SHIFT
    blank_mask = BLANK_MASK
    goal = GOAL

    while keys:
        key = keys[0]
        bucket = buckets[key]
        state, codes, md, g, blank, prev_blank = bucket.pop()
        if not bucket:
            pop_key(keys)
            del buckets[key]
        if best_g.get(state) != g:
            continue  # stale copy, a cheaper route was already expanded
        if state == goal:
            return g
        ng = g + 1
        for nb in neighbors[blank]:
            if nb == prev_blank:
                continue  # undoing the last move is never useful
            tile = (state >> (4 * nb)) & 15
            nstate = state ^ (tile << (4 * nb)) ^ (tile << (4 * blank))
            if best_g.get(nstate, 99) <= ng:
                continue
            best_g[nstate] = ng
            nmd = md + md_table[tile][blank] - md_table[tile][nb]
            shift = tile_shift[tile]
            ncodes = codes ^ (blank * blank_mask) ^ (nb * blank_mask) \
                ^ (nb << shift) ^ (blank << shift)
            nh = nmd + d0[ncodes & 0xFFFFFF] \
                + d1[(ncodes >> 24) & 0xFFFFFF] \
                + d2[(ncodes >> 48) & 0xFFFFFF]
            nkey = (ng + nh) * 128 + (127 - ng)
            node = (nstate, ncodes, nmd, ng, nb, blank)
            existing = buckets.get(nkey)
            if existing is None:
                buckets[nkey] = [node]
                push_key(keys, nkey)
            else:
                existing.append(node)
    return -1  # unsolvable board


def main():
    tables = load_tables()
    if os.path.isdir("/input"):
        names = [n for n in sorted(os.listdir("/input"))
                 if n.endswith(".in")]
        if not names:
            return
        name = names[0]
        with open(os.path.join("/input", name)) as fh:
            numbers = [int(x) for x in fh.read().split()]
        answers = [solve(numbers[i:i + 16], tables)
                   for i in range(0, len(numbers) - 15, 16)]
        os.makedirs("/output", exist_ok=True)
        out_name = name[:-3] + ".out"
        with open(os.path.join("/output", out_name), "w") as fh:
            fh.write("".join("%d\n" % a for a in answers))
    else:
        numbers = [int(x) for x in sys.stdin.read().split()]
        answers = [solve(numbers[i:i + 16], tables)
                   for i in range(0, len(numbers) - 15, 16)]
        sys.stdout.write("".join("%d\n" % a for a in answers))


if __name__ == "__main__":
    main()
