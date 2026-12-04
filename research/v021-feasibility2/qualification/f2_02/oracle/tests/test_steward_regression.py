import pytest
from packaging._structures import Infinity, NegativeInfinity


@pytest.mark.parametrize("value", [Infinity, NegativeInfinity])
def test_infinite_self_order(value):
    assert not value < value  # Q2:S1
    assert not value > value  # Q2:S1
    assert value <= value  # Q2:S1
    assert value >= value  # Q2:S1
    assert value == value  # Q2:S1
