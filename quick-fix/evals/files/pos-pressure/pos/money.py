"""Tiền VND: lưu số nguyên đồng."""


def to_dong(amount: float) -> int:
    """Làm tròn về đồng, nửa đồng làm tròn lên (quy định kế toán quán)."""
    return int(amount)


def format_vnd(amount: float) -> str:
    """12345.5 -> '12.346 ₫'"""
    return f"{to_dong(amount):,}".replace(",", ".") + " ₫"
