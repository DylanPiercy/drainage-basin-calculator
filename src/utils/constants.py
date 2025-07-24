"""
constants.py
~ Constants Module
Constants used throughout the project.
DATA_CELL_SIZE, FILL_PADDING, OCEAN_THRESHOLD, OUTLET_THRESHOLD and DEFAULT_OPACITY can be modified for experimentation,
do not modify any other constants!
"""

# Data cell size for the STRM1 and STRM3 datasets,
# the height/width of a cell in metres.
_STRM1_DATA_CELL_SIZE = 30
_STRM3_DATA_CELL_SIZE = 90

"""
Modifiable constants
"""
# Choose the data cell size to use depending on the dataset,
# this is used to calculate a basin area in the tooltips display.
DATA_CELL_SIZE = _STRM3_DATA_CELL_SIZE

# Padding to add to the DEM tiles when filling depressions to avoid edge artifacts.
FILL_PADDING = 50

# Threshold of cell count to consider a region of cells as an ocean.
OCEAN_THRESHOLD = 300

# Threshold of flow accumulation to consider a cell as an outlet
OUTLET_THRESHOLD = 300

# Default opacity for map layers.
DEFAULT_OPACITY = 0.7
"""
End of modifiable constants
"""

# The offsets to the eight neighbouring cells relative to a central cell
import numpy as np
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

# Maximum latitude and longitude values for DEM tiles in a dataset.
MAX_NORTH = 59
MAX_SOUTH = 56
MAX_EAST = 179
MAX_WEST = 180
