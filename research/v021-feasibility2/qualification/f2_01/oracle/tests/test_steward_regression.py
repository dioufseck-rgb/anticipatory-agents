from packaging.specifiers import SpecifierSet


def test_duplicate_equivalent_specifiers():
    a = SpecifierSet(">1.0.0,>1.0")
    b = SpecifierSet(">1.0")
    assert a == b  # Q2:S1
    assert hash(a) == hash(b)  # Q2:S1
    assert str(a) == str(b)  # Q2:S1


def test_combining_deduplicates():
    result = SpecifierSet(">=1.0") & SpecifierSet(">=1.0,<5.0")
    assert str(result) == "<5.0,>=1.0"  # Q2:S2
