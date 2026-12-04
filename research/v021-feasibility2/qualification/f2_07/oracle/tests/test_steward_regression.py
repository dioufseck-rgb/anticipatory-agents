import pytest
from packaging import tags
from packaging.utils import InvalidWheelFilename, parse_wheel_filename


@pytest.mark.parametrize("text", ["2-none-any", "2.7.6-none-any", "py3.2-none-any", "py+3-none-any"])
def test_invalid_interpreter(text):
    with pytest.raises(tags.InvalidTag):  # Q2:S1
        tags.parse_tag(text)


@pytest.mark.parametrize("interpreter", ["sillywalk", "graalpy311", "_custom"])
def test_custom_identifier(interpreter):
    assert tags.parse_tag(f"{interpreter}-none-any") == {tags.Tag(interpreter, "none", "any")}  # Q2:S2


def test_invalid_wheel_interpreter():
    with pytest.raises(InvalidWheelFilename):  # Q2:S3
        parse_wheel_filename("playlyfe-0.1.1-2.7.6-none-any.whl")
