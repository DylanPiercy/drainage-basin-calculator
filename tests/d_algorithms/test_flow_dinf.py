"""
test_flow_dinf.py
This test module tests the flow direction and accumulation of the D-Infinity algorithm.
"""
import pytest
import numpy as np

from d_algorithms.d_infinity import (
    calc_flow_direction_dinf,
    calc_flow_accumulation_dinf
)


@pytest.fixture
def nodata_val():
    """Provides a standard nodata value for tests."""
    return -32768


@pytest.fixture
def diagonal_flow_dem():
    """
    A simple 3x3 DEM that slopes uniformly. The D-infinity gradient
    calculation on this surface results in a pure South-East flow.
    """
    return np.array([
        [10, 9, 8],
        [9,  8, 7],
        [8,  7, 6]
    ], dtype=np.float64)


@pytest.fixture
def split_flow_dem():
    """
    A 4x4 DEM designed to trigger a flow split from cell (1,1).
    """
    return np.array([
        [12, 12, 11, 10],
        [11, 10,  9,  9],
        [ 8,  5,  7,  9],
        [ 8,  4,  6,  9]
    ], dtype=np.float64)


def test_dinf_direction_no_split(diagonal_flow_dem, nodata_val):
    """
    Tests D-Infinity flow direction on a simple plane. The algorithm
    calculates a pure South-East (SE) flow.
    """
    dem = diagonal_flow_dem
    mask = dem == nodata_val
    _, recs1, recs2 = calc_flow_direction_dinf(dem, mask, nodata_val, 1.0, 1.0)
    
    r1_rows, r1_cols, r1_wts = recs1
    _, _, r2_wts = recs2

    # Check the primary receiver.
    assert r1_rows[1, 1] == 0
    assert r1_cols[1, 1] == 2
    assert r1_wts[1, 1] == pytest.approx(1.0)

    # Check that the secondary receiver has no flow.
    assert r2_wts[1, 1] == pytest.approx(0.0)


def test_dinf_direction_with_split(split_flow_dem, nodata_val):
    """
    Tests D-Infinity flow direction on a surface that should cause a split.
    """
    dem = split_flow_dem
    mask = dem == nodata_val
    _, recs1, recs2 = calc_flow_direction_dinf(dem, mask, nodata_val, 1.0, 1.0)

    r1_rows, r1_cols, r1_wts = recs1
    r2_rows, r2_cols, r2_wts = recs2

    receiver1 = (r1_rows[1, 1], r1_cols[1, 1])
    weight1 = r1_wts[1, 1]
    receiver2 = (r2_rows[1, 1], r2_cols[1, 1])
    weight2 = r2_wts[1, 1]

    south_receiver = (2, 1)
    se_receiver = (2, 2)
    weight_south, weight_se = 0.625, 0.375

    assert {receiver1, receiver2} == {south_receiver, se_receiver}

    if receiver1 == south_receiver:
        assert weight1 == pytest.approx(weight_south)
        assert weight2 == pytest.approx(weight_se)
    else:
        assert weight1 == pytest.approx(weight_se)
        assert weight2 == pytest.approx(weight_south)


def test_dinf_accumulation_on_plane(diagonal_flow_dem, nodata_val):
    """
    Tests D-Infinity accumulation for the simple plane case.
    """
    dem = diagonal_flow_dem
    mask = dem == nodata_val
    _, recs1, recs2 = calc_flow_direction_dinf(dem, mask, nodata_val, 1.0, 1.0)
    acc = calc_flow_accumulation_dinf(dem, mask, nodata_val, recs1, recs2)

    assert acc[0, 2] == pytest.approx(2.0)
    assert acc[2, 2] == pytest.approx(1.0)
    assert acc[1, 2] == pytest.approx(1.0)


def test_dinf_accumulation_with_split(split_flow_dem, nodata_val):
    """
    Tests D-Infinity accumulation for the split-flow case.
    """
    dem = split_flow_dem
    mask = dem == nodata_val
    _, recs1, recs2 = calc_flow_direction_dinf(dem, mask, nodata_val, 1.0, 1.0)
    acc = calc_flow_accumulation_dinf(dem, mask, nodata_val, recs1, recs2)

    assert acc[2, 1] == pytest.approx(2.975, abs=1e-3)
    assert acc[2, 2] == pytest.approx(1.70833, abs=1e-3)
