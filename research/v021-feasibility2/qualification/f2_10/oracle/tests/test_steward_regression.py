import pytest
from packaging.markers import Marker


@pytest.mark.parametrize("variable", ["extras", "dependency_groups"])
def test_membership_name_is_canonical(variable):
    raw = Marker(f'"S_P__A_M" in {variable}')
    normalized = Marker(f'"s-p-a-m" in {variable}')
    assert str(raw) == f'"s-p-a-m" in {variable}'  # Q2:S1,S2
    assert raw == normalized  # Q2:S1,S2
    assert hash(raw) == hash(normalized)  # Q2:S1,S2


@pytest.mark.parametrize("variable", ["extras", "dependency_groups"])
def test_negated_membership_name_is_canonical(variable):
    raw = Marker(f'"Foo_Bar" not in {variable}')
    normalized = Marker(f'"foo-bar" not in {variable}')
    assert str(raw) == f'"foo-bar" not in {variable}'  # Q2:S1,S3
    assert raw == normalized  # Q2:S1,S3
    assert hash(raw) == hash(normalized)  # Q2:S1,S3
