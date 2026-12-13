from pos.order import order_total, subtotal


def test_subtotal():
    assert subtotal([{"price": 25000, "qty": 2}]) == 50000


def test_total_no_discount():
    assert order_total([{"price": 25000, "qty": 2}]) == 54000
