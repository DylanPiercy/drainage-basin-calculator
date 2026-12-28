"""Resolve filled flats across the entire DEM using disk-backed working arrays."""

from pathlib import Path

import numpy as np
from numba import njit


@njit
def _seed_flats(elevations, visited, queue, nodata):
    """Find equal-height cells bordering lower terrain or a valid drainage exit."""
    rows, cols = elevations.shape
    tail = 0
    for r in range(rows):
        for c in range(cols):
            z = elevations[r, c]
            if z == nodata:
                continue
            outlet = False
            equal = False
            for dr in range(-1, 2):
                for dc in range(-1, 2):
                    if dr == 0 and dc == 0:
                        continue
                    nr, nc = r + dr, c + dc
                    if nr < 0 or nc < 0 or nr >= rows or nc >= cols:
                        outlet = True
                    else:
                        nz = elevations[nr, nc]
                        outlet = outlet or nz == nodata or nz < z
                        equal = equal or nz == z
            if equal and outlet:
                visited[r, c] = 1
                queue[tail] = r * cols + c
                tail += 1
    return tail


@njit
def _grade_flats(elevations, resolved, visited, queue, tail):
    """Propagate increasing elevations away from outlets through equal-height cells."""
    rows, cols = elevations.shape
    head = 0
    while head < tail:
        r, c = queue[head] // cols, queue[head] % cols
        head += 1
        z = elevations[r, c]
        parent = resolved[r, c]
        # nextafter preserves a representable increment; a tiny floor avoids
        # subnormal gradients at zero that underflow in slope calculations.
        raised = max(np.nextafter(parent, np.inf), parent + 1e-12)
        for dr in range(-1, 2):
            for dc in range(-1, 2):
                if dr == 0 and dc == 0:
                    continue
                nr, nc = r + dr, c + dc
                if (0 <= nr < rows and 0 <= nc < cols) and (not visited[nr, nc] and elevations[nr, nc] == z):
                    visited[nr, nc] = 1
                    resolved[nr, nc] = raised
                    queue[tail] = nr * cols + nc
                    tail += 1


@njit
def _validate_gradients(elevations, resolved, nodata):
    """Reject trapped land and elevation changes that erase existing terrain gradients."""
    rows, cols = elevations.shape
    for r in range(rows):
        for c in range(cols):
            z = elevations[r, c]
            if z == nodata:
                continue
            value = resolved[r, c]
            drains = False
            for dr in range(-1, 2):
                for dc in range(-1, 2):
                    if dr == 0 and dc == 0:
                        continue
                    nr, nc = r + dr, c + dc
                    if nr < 0 or nc < 0 or nr >= rows or nc >= cols:
                        drains = True
                        continue
                    nz = elevations[nr, nc]
                    if nz == nodata:
                        drains = True
                    else:
                        neighbour = resolved[nr, nc]
                        drains = drains or neighbour < value
                        if nz > z and neighbour <= value:
                            return False
            if not drains:
                return False
    return True


def resolve_flats(elevations: np.memmap, nodata: float, work_dir: Path) -> np.memmap:
    """Add tiny downhill gradients using a disk-backed, 64-bit FIFO.

    The fill levels remain unmodified for comparisons. Only flat cells are
    raised; every cell is queued at most once, including across tile edges.
    """
    resolved = np.memmap(work_dir / "resolved.dat", mode="w+", dtype=np.float64, shape=elevations.shape)
    visited = np.memmap(work_dir / "visited.dat", mode="w+", dtype=np.uint8, shape=elevations.shape)
    queue = np.memmap(work_dir / "queue.dat", mode="w+", dtype=np.int64, shape=(elevations.size,))

    # Copy bounded row strips; the arrays themselves are backed by files.
    for row in range(0, elevations.shape[0], 64):
        resolved[row : row + 64] = elevations[row : row + 64]

    tail = _seed_flats(elevations, visited, queue, nodata)
    _grade_flats(elevations, resolved, visited, queue, tail)
    if not _validate_gradients(elevations, resolved, nodata):
        raise RuntimeError("[Depression Filler]: Flat resolution could not preserve drainage gradients.")

    resolved.flush()
    del visited, queue
    return resolved
