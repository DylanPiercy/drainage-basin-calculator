"""
test_flow_d8.py
This test module tests the flow direction and accumulation of the D8 algorithm
"""
import pytest
import numpy as np

from d_algorithms.d_8 import (
    calc_flow_direction_d8,
    calc_flow_accumulation_d8
)


@pytest.fixture
def nodata_val():
    """Provides a standard nodata value for tests."""
    return -32768


@pytest.fixture
def simple_slope_dem():
    """A simple 3x3 DEM that slopes uniformly to the southeast."""
    return np.array([
        [10, 9, 8],
        [9,  8, 7],
        [8,  7, 6]
    ], dtype=np.float64)


@pytest.fixture
def cardinal_flow_dem():
    """A 3x3 DEM where flow from the center should be directly south."""
    return np.array([
        [10, 10, 10],
        [10, 8,  10],
        [10, 5,  10]
    ], dtype=np.float64)


@pytest.fixture
def valley_dem():
    """A 4x4 DEM with a valley feature to test accumulation."""
    return np.array([
        [10, 10, 10, 10],
        [9,  8,  8,  9],
        [10, 7,  6,  10],
        [10, 10, 5,  10]
    ], dtype=np.float64)


def test_flow_direction_diagonal(simple_slope_dem, nodata_val):
    """
    Tests flow direction on a simple, uniform slope.
    The flow from the center cell (1,1) should be to the southeast.
    """
    dem = simple_slope_dem
    angles, _, _ = calc_flow_direction_d8(dem, nodata_val, 1.0, 1.0)
    assert angles[1, 1] == 135.0


def test_flow_direction_cardinal(cardinal_flow_dem, nodata_val):
    """
    Tests flow direction to a cardinal neighbor (non-diagonal).
    The flow from the center cell (1,1) should be directly south.
    """
    dem = cardinal_flow_dem
    angles, _, _ = calc_flow_direction_d8(dem, nodata_val, 1.0, 1.0)
    assert angles[1, 1] == 180.0


def test_flow_accumulation_valley(valley_dem, nodata_val):
    """
    Tests flow accumulation in a valley.
    This test traces the flow path and checks accumulated values at key points.
    """
    dem = valley_dem
    mask = dem == nodata_val
    _, r_rows, r_cols = calc_flow_direction_d8(dem, nodata_val, 1.0, 1.0)
    acc = calc_flow_accumulation_d8(dem, mask, nodata_val, r_rows, r_cols)

    # acc[2,1] receives from no other interior cells, so it stays 1.
    # acc[2,2] receives from (1,1) and (1,2). Total = 1(self) + 1 + 1 = 3.
    # acc[3,2] receives from (2,1) and (2,2). Total = 1(self) + 1 + 3 = 5.

    assert acc[2, 1] == 1.0
    assert acc[2, 2] == 3.0
    assert acc[3, 2] == 5.0


def test_flow_accumulation_on_simple_slope(simple_slope_dem, nodata_val):
    """
    Tests flow accumulation on the simple uniform slope.
    The center cell should flow to the lowest point.
    """
    dem = simple_slope_dem
    mask = dem == nodata_val
    _, r_rows, r_cols = calc_flow_direction_d8(dem, nodata_val, 1.0, 1.0)
    acc = calc_flow_accumulation_d8(dem, mask, nodata_val, r_rows, r_cols)

    assert acc[2, 2] == 2.0
