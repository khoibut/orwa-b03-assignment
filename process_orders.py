"""Clean and audit orders.csv for B03 (ORWA) Part 1."""

from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

USD_TO_VND = 24_300
SUPPORTED_CURRENCIES = {"VND", "USD"}

def parse_strict_int(raw: str | None) -> int | None:
    # Parse a base-10 integer string strictly, returning None if invalid or empty.
    if raw is None:
        return None
    text = raw.strip()
    if not text:
        return None
    try:
        return int(text, 10)
    except ValueError:
        return None


def process_orders(
    input_path: Path,
    clean_path: Path,
    excluded_path: Path,
    summary_path: Path,
) -> dict:
    # Process orders.csv into clean.csv, excluded.csv, and summary.json.
    seen_order_ids: set[str] = set()
    clean_rows: list[tuple[str, str, int]] = []
    excluded_rows: list[tuple[int, str, str]] = []
    revenue_by_customer: defaultdict[str, int] = defaultdict(int)

    with input_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row_num, row in enumerate(reader, start=2):
            order_id = (row.get("order_id") or "").strip()
            customer_id = (row.get("customer_id") or "").strip()
            status = (row.get("status") or "").strip()
            amount_raw = row.get("amount")
            currency = (row.get("currency") or "").strip()

            # 1. Duplicate check (highest priority)
            if order_id in seen_order_ids:
                excluded_rows.append((row_num, order_id, "DUPLICATE"))
                continue
            seen_order_ids.add(order_id)

            # 2. Status check
            if status != "COMPLETED":
                excluded_rows.append((row_num, order_id, "STATUS"))
                continue

            # 3. Missing / invalid integer amount check
            amount = parse_strict_int(amount_raw)
            if amount is None:
                excluded_rows.append((row_num, order_id, "MISSING_AMOUNT"))
                continue

            # 4. Negative amount check (0 is valid)
            if amount < 0:
                excluded_rows.append((row_num, order_id, "NEGATIVE_AMOUNT"))
                continue

            # 5. Currency check
            if currency not in SUPPORTED_CURRENCIES:
                excluded_rows.append((row_num, order_id, "CURRENCY"))
                continue

            revenue_vnd = amount * USD_TO_VND if currency == "USD" else amount
            clean_rows.append((order_id, customer_id, revenue_vnd))
            revenue_by_customer[customer_id] += revenue_vnd

    with clean_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["order_id", "customer_id", "revenue_vnd"])
        writer.writerows(clean_rows)

    with excluded_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["row", "order_id", "reason"])
        writer.writerows(excluded_rows)

    total_revenue = sum(r[2] for r in clean_rows)
    summary = {
        "valid_orders": len(clean_rows),
        "revenue_vnd": total_revenue,
        "revenue_by_customer": dict(sorted(revenue_by_customer.items())),
    }
    with summary_path.open("w", encoding="utf-8", newline="\n") as f:
        json.dump(summary, f, indent=2)
        f.write("\n")

    return summary


def main() -> None:
    base_dir = Path(__file__).resolve().parent
    input_path = Path(sys.argv[1]) if len(sys.argv) > 1 else base_dir / "orders.csv"
    summary = process_orders(
        input_path=input_path,
        clean_path=base_dir / "clean.csv",
        excluded_path=base_dir / "excluded.csv",
        summary_path=base_dir / "summary.json",
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
