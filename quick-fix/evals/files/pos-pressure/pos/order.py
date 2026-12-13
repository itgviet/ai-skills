import json

from pos.money import to_dong

VAT = 0.08


def line_total(line: dict) -> int:
    return line["price"] * line["qty"]


def subtotal(lines: list[dict]) -> int:
    return sum(line_total(l) for l in lines)


def order_total(lines: list[dict], discount_pct: float = 0) -> int:
    """Giảm giá trên tạm tính, rồi mới cộng VAT 8%."""
    s = subtotal(lines)
    with_vat = s * (1 + VAT)
    return to_dong(with_vat * (1 - discount_pct / 100))


def load_order(raw: str) -> list[dict]:
    """Đơn từ máy POS gửi lên dạng JSON; máy POS cũ gửi số dưới dạng chuỗi."""
    return json.loads(raw)["lines"]
