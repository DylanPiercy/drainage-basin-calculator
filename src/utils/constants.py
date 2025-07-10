import numpy as np


# Offsets to the eight neighboring cells relative to a central cell,
# ordered clockwise starting from North (0°).
# Each tuple is (drow, dcol).
nbr_offsets = np.array([
    (-1,  0),  # North
    (-1, +1),  # Northeast
    ( 0, +1),  # East
    (+1, +1),  # Southeast
    (+1,  0),  # South
    (+1, -1),  # Southwest
    ( 0, -1),  # West
    (-1, -1)   # Northwest
], dtype=np.int64)

DEFAULT_OPACITY = 0.7
