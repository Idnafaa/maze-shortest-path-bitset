"""Shortest path through grid mazes, tuned for CPU time.

Two breadth-first searches share the work, picked per maze:

* A bitset search keeps the whole frontier in one Python integer,
  one bit per cell, so a level is a handful of big-integer shifts
  and masks.  It wins whenever the frontier is wide (open grids,
  random walls, rooms, lattices, looped mazes), because its cost
  per level depends on the grid size, not on how many cells the
  frontier holds.  Levels run in batches of eight; the exit is
  only tested between batches, and a batch that reaches it is
  replayed level by level to pin down the exact distance.

* A cell search walks an explicit queue over a list of byte
  values, marking visited cells as walls.  It wins when the
  frontier stays narrow for thousands of levels (perfect mazes,
  serpentines, dense walls), where the bitset would pay for the
  whole grid at every step.

Wall share and the Manhattan distance choose the first search.
A watchdog inside the bitset search watches the frontier size:
if it stays narrow and flat early on, the maze is corridor-like
and the cell search takes over, either restarting (early, when
little is lost) or converting the visited bitset into a marked
grid and continuing from the live frontier (late).
"""

import os
import sys

# Byte -> '0'/'1' table for packing a maze into an integer:
# walls and row breaks become 0, every open cell becomes 1.
_BITS = bytes(48 if byte in (35, 10) else 49 for byte in range(256))

# Packed byte -> its eight bits as separate 0/1 bytes, used when a
# visited bitset is expanded back into a per-cell grid.
_SPREAD = [bytes((byte >> shift) & 1 for shift in range(8))
           for byte in range(256)]


def _cell_search(grid, stride, queue, depth, exit_at):
    """Breadth-first search over an explicit queue of cell indexes.

    ``grid`` is a list of byte values with a wall border row above
    and below and wall bytes where the row breaks were, so the
    four neighbours of any queued cell are always in range and
    never wrap.  Visited cells are overwritten with the wall byte.
    ``queue`` starts as one whole frontier at distance ``depth``.
    """
    append = queue.append
    in_level = len(queue)
    next_level = 0
    for cell in queue:
        neighbour = cell - 1
        if grid[neighbour] != 35:
            if neighbour == exit_at:
                return depth + 1
            grid[neighbour] = 35
            append(neighbour)
            next_level += 1
        neighbour = cell + 1
        if grid[neighbour] != 35:
            if neighbour == exit_at:
                return depth + 1
            grid[neighbour] = 35
            append(neighbour)
            next_level += 1
        neighbour = cell - stride
        if grid[neighbour] != 35:
            if neighbour == exit_at:
                return depth + 1
            grid[neighbour] = 35
            append(neighbour)
            next_level += 1
        neighbour = cell + stride
        if grid[neighbour] != 35:
            if neighbour == exit_at:
                return depth + 1
            grid[neighbour] = 35
            append(neighbour)
            next_level += 1
        in_level -= 1
        if in_level == 0:
            if next_level == 0:
                break
            depth += 1
            in_level = next_level
            next_level = 0
    return -1


def _padded_grid(segment, stride):
    """Maze bytes as a list of ints with wall rows top and bottom."""
    border = b"#" * stride
    body = segment.replace(b"\n", b"#")
    return list(border + body + border)


def _solve_by_cells(segment, columns, start, exit_at):
    stride = columns + 1
    grid = _padded_grid(segment, stride)
    origin = start + stride
    grid[origin] = 35
    return _cell_search(grid, stride, [origin], 0, exit_at + stride)


def _continue_by_cells(segment, columns, open_bits, unvisited,
                       frontier, depth, exit_at):
    """Hand a live bitset frontier over to the cell search.

    The visited set is the open cells no longer unvisited.  Its
    packed bits are spread to one byte per cell, scaled to the
    wall byte where visited, and OR-ed over the padded grid, so
    the cell search sees walls exactly where the bitset search
    has already been.
    """
    stride = columns + 1
    grid_bytes = b"#" * stride + segment.replace(b"\n", b"#") + b"#" * stride
    visited = open_bits ^ unvisited
    packed = visited.to_bytes((len(grid_bytes) + 7) // 8, "little")
    spread = b"".join(map(_SPREAD.__getitem__, packed))[:len(grid_bytes)]
    marked = (int.from_bytes(grid_bytes, "little")
              | int.from_bytes(spread, "little") * 35)
    grid = list(marked.to_bytes(len(grid_bytes), "little"))
    queue = []
    while frontier:
        lowest = frontier & -frontier
        queue.append(lowest.bit_length() - 1)
        frontier ^= lowest
    return _cell_search(grid, stride, queue, depth, exit_at)


def _solve_by_bits(segment, columns, start, exit_at):
    """Bitset breadth-first search; may hand over to the cell search.

    Bit ``i`` of every integer is cell ``i`` of the padded grid
    (one wall row on top, row breaks as wall bits), so neighbours
    are shifts by 1 and by the stride.  ``unvisited`` holds the
    open cells not yet reached; each level moves the new frontier
    out of it with an xor, since the frontier is a subset.
    """
    stride = columns + 1
    open_bits = int(segment.translate(_BITS)[::-1], 2) << stride
    origin = start + stride
    goal = exit_at + stride
    unvisited = open_bits & ~(1 << origin)
    frontier = 1 << origin
    goal_bit = 1 << goal
    depth = 0
    narrow = max(12, len(segment) // 6000)
    previous_width = None
    next_check = 48
    while frontier:
        saved_frontier, saved_unvisited, saved_depth = (
            frontier, unvisited, depth)
        for _ in range(8):
            if not frontier:
                break
            depth += 1
            frontier = unvisited & ((frontier << 1) | (frontier >> 1)
                                    | (frontier << stride)
                                    | (frontier >> stride))
            unvisited ^= frontier
        if not unvisited & goal_bit:
            # The exit was reached inside this batch (or never):
            # replay it one level at a time for the exact depth.
            frontier, unvisited, depth = (
                saved_frontier, saved_unvisited, saved_depth)
            while frontier:
                depth += 1
                frontier = unvisited & ((frontier << 1) | (frontier >> 1)
                                        | (frontier << stride)
                                        | (frontier >> stride))
                if frontier & goal_bit:
                    return depth
                unvisited ^= frontier
            return -1
        if depth >= next_check:
            width = frontier.bit_count()
            hand_over = False
            if previous_width is not None and width <= previous_width + 4:
                if depth <= 96 and width <= 8:
                    hand_over = True
                elif depth <= 96 and width <= narrow:
                    # A narrow, flat frontier in a grid of mostly
                    # four-way cells is a wide serpentine: its path
                    # is thousands of levels the bitset would pay
                    # full-grid price for.  Random walls keep a
                    # narrow frontier too, but their cells rarely
                    # have four open neighbours.
                    four_way = (open_bits & (open_bits << 1)
                                & (open_bits >> 1) & (open_bits << stride)
                                & (open_bits >> stride)).bit_count()
                    hand_over = four_way * 4 > open_bits.bit_count()
                elif depth > 96 and width <= 8 and previous_width <= 8:
                    hand_over = True
            if hand_over:
                if depth <= 160:
                    return _solve_by_cells(segment, columns, start, exit_at)
                return _continue_by_cells(segment, columns, open_bits,
                                          unvisited, frontier, depth, goal)
            previous_width = width
            next_check = depth + (48 if depth < 96 else 64)
    return -1


def solve(segment, columns):
    """Shortest S-to-E distance in one maze, or -1 when unreachable.

    ``segment`` is the maze rows joined by newlines with a trailing
    newline; ``columns`` is the row width.
    """
    stride = columns + 1
    start = segment.find(83)
    exit_at = segment.find(69)
    start_row, start_col = divmod(start, stride)
    exit_row, exit_col = divmod(exit_at, stride)
    manhattan = abs(start_row - exit_row) + abs(start_col - exit_col)
    walls = segment.count(35)
    size = len(segment)
    # Wall-dense mazes (perfect, serpentine, dense) keep a narrow
    # frontier for a very long path: walk cells.  The same goes
    # when even the Manhattan lower bound is so many levels that
    # full-grid bitset steps cannot beat visiting each open cell
    # once (long thin grids, single corridors).
    if walls * 200 >= size * 97 or manhattan * size >= (size - walls) * 1450:
        return _solve_by_cells(segment, columns, start, exit_at)
    return _solve_by_bits(segment, columns, start, exit_at)


def answers(data):
    """One answer line per maze in the input bytes."""
    lines = []
    for block in data.rstrip(b"\n").split(b"\n\n"):
        if not block:
            continue
        break_at = block.find(b"\n")
        columns = len(block) if break_at < 0 else break_at
        lines.append(str(solve(block + b"\n", columns)))
    return "\n".join(lines) + "\n"


def main():
    names = []
    if os.path.isdir("/input"):
        names = [name for name in os.listdir("/input")
                 if name.endswith(".in")]
    if names:
        name = sorted(names)[0]
        with open(os.path.join("/input", name), "rb") as handle:
            data = handle.read()
        os.makedirs("/output", exist_ok=True)
        out_path = os.path.join("/output", name[:-3] + ".out")
        with open(out_path, "w") as handle:
            handle.write(answers(data))
    else:
        sys.stdout.write(answers(sys.stdin.buffer.read()))


if __name__ == "__main__":
    main()
