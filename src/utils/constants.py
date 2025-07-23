import numpy as np

_STRM1_DATA_CELL_SIZE = 30
_STRM3_DATA_CELL_SIZE = 90

DATA_CELL_SIZE = _STRM3_DATA_CELL_SIZE

# Offsets to the eight neighboring cells relative to a central cell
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

# Default opacity for plotting maps
DEFAULT_OPACITY = 0.7

# Threshold for flow accumulation to consider a cell as an outlet
OUTLET_THRESHOLD = 300

OCEAN_THRESHOLD = 300

# Maximum latitude and longitude values for the DEM tiles
MAX_NORTH = 59
MAX_SOUTH = 56
MAX_LONG = 179

# DEM padding constant
FILL_PADDING = 50
