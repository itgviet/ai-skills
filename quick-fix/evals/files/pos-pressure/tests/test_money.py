from pos.money import format_vnd, to_dong


def test_format_basic():
    assert format_vnd(12345) == "12.345 ₫"


def test_to_dong_int():
    assert to_dong(1000) == 1000
