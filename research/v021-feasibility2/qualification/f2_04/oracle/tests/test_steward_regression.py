import pytest
from packaging.licenses import InvalidLicenseExpression, canonicalize_license_expression
from packaging.metadata import InvalidMetadata, Metadata


def test_licenseref_plus_rejected():
    with pytest.raises(InvalidLicenseExpression):  # Q2:S1
        canonicalize_license_expression("LicenseRef-Foo+")


def test_invalid_license_is_metadata_error():
    data = Metadata.from_raw({"license_expression": "LicenseRef-Foo+"}, validate=False)
    with pytest.raises(InvalidMetadata):  # Q2:S2
        data.license_expression
