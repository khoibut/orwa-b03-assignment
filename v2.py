"""Checkout pricing CLI (v2 with eligible base) for B03 (ORWA) Part 3."""

from __future__ import annotations

import json
import sys
from typing import Any

MAX_AMOUNT = 1_000_000_000
AUTO_THRESHOLD = 460_000
AUTO_CAP = 80_000
FREE_SHIP_THRESHOLD = 990_000
VOUCHER_THRESHOLD = 695_000
VOUCHER_CAP = 74_000


def is_strict_int(value: Any) -> bool:
    # bool subclasses int in Python, so reject it explicitly
    return isinstance(value, int) and not isinstance(value, bool)


def is_strict_bool(value: Any) -> bool:
    return isinstance(value, bool)


def solve(item: Any) -> dict[str, Any]:
    if not isinstance(item, dict):
        return {"id": None, "error": "INVALID_INPUT"}

    item_id = item.get("id")
    if not isinstance(item_id, str) or not item_id:
        return {"id": item_id, "error": "INVALID_INPUT"}

    required_keys = ("subtotal", "shipping", "voucher", "eligible")
    if any(k not in item for k in required_keys):
        return {"id": item_id, "error": "INVALID_INPUT"}

    subtotal = item["subtotal"]
    shipping = item["shipping"]
    voucher = item["voucher"]
    eligible = item["eligible"]

    if (
        not is_strict_int(subtotal)
        or not (0 <= subtotal <= MAX_AMOUNT)
        or not is_strict_int(shipping)
        or not (0 <= shipping <= MAX_AMOUNT)
        or not is_strict_bool(voucher)
        or not is_strict_int(eligible)
        or not (0 <= eligible <= subtotal)
    ):
        return {"id": item_id, "error": "INVALID_INPUT"}

    # Discounts and the 15% cap use eligible; free shipping and total still use subtotal
    automatic_discount = (
        min((eligible * 11) // 100, AUTO_CAP) if eligible > AUTO_THRESHOLD else 0
    )

    if voucher and eligible >= VOUCHER_THRESHOLD:
        combined_cap = (eligible * 15) // 100
        voucher_discount = min(VOUCHER_CAP, max(0, combined_cap - automatic_discount))
    else:
        voucher_discount = 0

    effective_shipping = 0 if subtotal >= FREE_SHIP_THRESHOLD else shipping
    total = subtotal - automatic_discount - voucher_discount + effective_shipping
    return {
        "id": item_id,
        "automatic_discount": automatic_discount,
        "voucher_discount": voucher_discount,
        "shipping": effective_shipping,
        "total": total,
    }


def main() -> None:
    if len(sys.argv) > 1:
        with open(sys.argv[1], "r", encoding="utf-8-sig") as f:
            rows = json.load(f)
    else:
        rows = json.load(sys.stdin)

    if not isinstance(rows, list):
        raise ValueError("Input JSON root must be an array")

    print(json.dumps([solve(row) for row in rows], indent=2))


if __name__ == "__main__":
    main()
