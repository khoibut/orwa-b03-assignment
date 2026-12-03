"""Automated test suite for B03 (ORWA) Parts 1, 2, and 3 using stdlib unittest."""

from __future__ import annotations

import csv
import json
import random
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from decimal import Decimal
from pathlib import Path

import process_orders
import v1
import v2

BASE_DIR = Path(__file__).resolve().parent


def run_cli(script_name: str, payload: list, use_file: bool = False) -> list:
    # Run v1.py or v2.py via file argument or stdin and parse JSON output.
    script_path = BASE_DIR / script_name
    if use_file:
        with tempfile.TemporaryDirectory() as tmpdir:
            in_file = Path(tmpdir) / "input.json"
            in_file.write_text(json.dumps(payload), encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(script_path), str(in_file)],
                capture_output=True,
                text=True,
                check=True,
            )
    else:
        proc = subprocess.run(
            [sys.executable, str(script_path)],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            check=True,
        )
    return json.loads(proc.stdout)


class TestPart1Orders(unittest.TestCase):
    def test_part1_outputs_and_reconciliation(self) -> None:
        with (BASE_DIR / "clean.csv").open("r", encoding="utf-8") as f:
            clean_rows = list(csv.DictReader(f))
        with (BASE_DIR / "excluded.csv").open("r", encoding="utf-8") as f:
            excluded_rows = list(csv.DictReader(f))
        summary = json.loads((BASE_DIR / "summary.json").read_text(encoding="utf-8"))

        self.assertEqual(len(clean_rows) + len(excluded_rows), 50)
        self.assertEqual(summary["valid_orders"], len(clean_rows))
        self.assertEqual(summary["valid_orders"], 20)
        self.assertEqual(summary["revenue_vnd"], 9_738_900)
        self.assertEqual(sum(int(r["revenue_vnd"]) for r in clean_rows), summary["revenue_vnd"])
        self.assertEqual(sum(summary["revenue_by_customer"].values()), summary["revenue_vnd"])

        clean_by_id = {r["order_id"]: r for r in clean_rows}
        self.assertEqual(int(clean_by_id["O030"]["revenue_vnd"]), 0)
        self.assertEqual(int(clean_by_id["O006"]["revenue_vnd"]), 23 * 24_300)

        excl_by_row = {int(r["row"]): (r["order_id"], r["reason"]) for r in excluded_rows}
        self.assertEqual(excl_by_row[17], ("O030", "DUPLICATE"))
        self.assertEqual(excl_by_row[22], ("O018", "NEGATIVE_AMOUNT"))
        self.assertEqual(excl_by_row[27], ("O012", "MISSING_AMOUNT"))
        self.assertEqual(excl_by_row[29], ("O006", "DUPLICATE"))
        self.assertEqual(excl_by_row[31], ("O002", "DUPLICATE"))
        self.assertEqual(excl_by_row[35], ("O024", "CURRENCY"))
        self.assertEqual(excl_by_row[40], ("O012", "DUPLICATE"))
        self.assertEqual(excl_by_row[51], ("O001", "DUPLICATE"))

        reason_counts = Counter(r["reason"] for r in excluded_rows)
        self.assertEqual(
            dict(reason_counts),
            {
                "STATUS": 22,
                "DUPLICATE": 5,
                "MISSING_AMOUNT": 1,
                "NEGATIVE_AMOUNT": 1,
                "CURRENCY": 1,
            },
        )

    def test_process_orders_direct_and_priority_rules(self) -> None:
        # 1. Running process_orders on orders.csv must reproduce clean.csv, excluded.csv, summary.json identically.
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            summary = process_orders.process_orders(
                input_path=BASE_DIR / "orders.csv",
                clean_path=tmp / "clean.csv",
                excluded_path=tmp / "excluded.csv",
                summary_path=tmp / "summary.json",
            )
            self.assertEqual(summary, json.loads((BASE_DIR / "summary.json").read_text(encoding="utf-8")))
            self.assertEqual((tmp / "clean.csv").read_bytes(), (BASE_DIR / "clean.csv").read_bytes())
            self.assertEqual((tmp / "excluded.csv").read_bytes(), (BASE_DIR / "excluded.csv").read_bytes())
            self.assertEqual((tmp / "summary.json").read_bytes(), (BASE_DIR / "summary.json").read_bytes())

            # 2. Synthetic CSV verifying every adjacent priority pair and customer omission.
            synth_csv = tmp / "synth.csv"
            synth_csv.write_text(
                "\n".join(
                    [
                        "order_id,customer_id,status,amount,currency",
                        "A1,C_VALID,COMPLETED,0,VND",          # row 2: valid 0 VND
                        "A2,C_VALID,COMPLETED,10,USD",         # row 3: valid 243,000 VND
                        "A1,C_DUP,PENDING,,EUR",               # row 4: DUPLICATE beats STATUS+MISSING+CURRENCY
                        "A3,C_ONLY_BAD,CANCELLED,-5,EUR",      # row 5: STATUS beats NEGATIVE+CURRENCY
                        "A4,C_ONLY_BAD,REFUNDED,,EUR",         # row 6: STATUS beats MISSING+CURRENCY
                        "A5,C_ONLY_BAD,COMPLETED,,EUR",        # row 7: MISSING_AMOUNT beats CURRENCY
                        "A6,C_ONLY_BAD,COMPLETED,-1,EUR",      # row 8: NEGATIVE_AMOUNT beats CURRENCY
                        "A7,C_ONLY_BAD,COMPLETED,100,EUR",     # row 9: CURRENCY
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            synth_summary = process_orders.process_orders(
                input_path=synth_csv,
                clean_path=tmp / "s_clean.csv",
                excluded_path=tmp / "s_excl.csv",
                summary_path=tmp / "s_sum.json",
            )
            self.assertEqual(synth_summary["valid_orders"], 2)
            self.assertEqual(synth_summary["revenue_vnd"], 243_000)
            self.assertEqual(synth_summary["revenue_by_customer"], {"C_VALID": 243_000})

            with (tmp / "s_excl.csv").open("r", encoding="utf-8") as f:
                s_excl = [(int(r["row"]), r["order_id"], r["reason"]) for r in csv.DictReader(f)]
            self.assertEqual(
                s_excl,
                [
                    (4, "A1", "DUPLICATE"),
                    (5, "A3", "STATUS"),
                    (6, "A4", "STATUS"),
                    (7, "A5", "MISSING_AMOUNT"),
                    (8, "A6", "NEGATIVE_AMOUNT"),
                    (9, "A7", "CURRENCY"),
                ],
            )

            # 3. UTF-8 BOM CSV exported from Excel must parse order_id cleanly.
            bom_csv = tmp / "bom.csv"
            bom_csv.write_bytes(b"\xef\xbb\xbforder_id,customer_id,status,amount,currency\nB1,C1,COMPLETED,1000,VND\n")
            bom_summary = process_orders.process_orders(
                input_path=bom_csv,
                clean_path=tmp / "b_clean.csv",
                excluded_path=tmp / "b_excl.csv",
                summary_path=tmp / "b_sum.json",
            )
            self.assertEqual(bom_summary, {"valid_orders": 1, "revenue_vnd": 1000, "revenue_by_customer": {"C1": 1000}})


class TestPart2V1(unittest.TestCase):
    def test_v1_sample_cli_file_and_stdin(self) -> None:
        sample = json.loads((BASE_DIR / "sample_v1.json").read_text(encoding="utf-8"))
        expected = [
            {"id": "S1", "automatic_discount": 0, "voucher_discount": 0, "shipping": 30000, "total": 30000},
            {"id": "S2", "automatic_discount": 0, "voucher_discount": 0, "shipping": 30000, "total": 30000},
            {"id": "S3", "automatic_discount": 0, "voucher_discount": 0, "shipping": 30000, "total": 30001},
        ]
        self.assertEqual(run_cli("v1.py", sample, use_file=True), expected)
        self.assertEqual(run_cli("v1.py", sample, use_file=False), expected)

    def test_v1_pricing_boundaries(self) -> None:
        cases = [
            (460_000, 30_000, False, 0, 0, 30_000, 490_000),
            (460_001, 30_000, False, 50_600, 0, 30_000, 439_401),
            (727_272, 20_000, False, 79_999, 0, 20_000, 667_273),
            (727_273, 20_000, False, 80_000, 0, 20_000, 667_273),
            (800_000, 20_000, False, 80_000, 0, 20_000, 740_000),
            (694_999, 25_000, True, 76_449, 0, 25_000, 643_550),
            (695_000, 25_000, True, 76_450, 27_800, 25_000, 615_750),
            (989_999, 25_000, False, 80_000, 0, 25_000, 934_999),
            (990_000, 25_000, False, 80_000, 0, 0, 910_000),
            (989_999, 25_000, True, 80_000, 68_499, 25_000, 866_500),
            (990_000, 25_000, True, 80_000, 68_500, 0, 841_500),
            (1_026_666, 50_000, True, 80_000, 73_999, 0, 872_667),
            (1_026_667, 50_000, True, 80_000, 74_000, 0, 872_667),
            (1_000_000_000, 1_000_000_000, True, 80_000, 74_000, 0, 999_846_000),
        ]
        for subtotal, shipping, voucher, exp_auto, exp_voucher, exp_ship, exp_total in cases:
            with self.subTest(subtotal=subtotal, voucher=voucher):
                res = v1.solve(
                    {"id": "T", "subtotal": subtotal, "shipping": shipping, "voucher": voucher, "extra": 123}
                )
                self.assertEqual(
                    res,
                    {
                        "id": "T",
                        "automatic_discount": exp_auto,
                        "voucher_discount": exp_voucher,
                        "shipping": exp_ship,
                        "total": exp_total,
                    },
                )

    def test_v1_invalid_inputs_and_batch_isolation(self) -> None:
        bad_items = [
            {"id": "B1", "subtotal": True, "shipping": 0, "voucher": False},
            {"id": "B2", "subtotal": 500_000, "shipping": False, "voucher": False},
            {"id": "B3", "subtotal": "500000", "shipping": 0, "voucher": False},
            {"id": "B4", "subtotal": 500_000.0, "shipping": 0, "voucher": False},
            {"id": "B5", "subtotal": None, "shipping": 0, "voucher": False},
            {"id": "B6", "subtotal": -1, "shipping": 0, "voucher": False},
            {"id": "B7", "subtotal": 1_000_000_001, "shipping": 0, "voucher": False},
            {"id": "B8", "subtotal": 500_000, "shipping": -5, "voucher": False},
            {"id": "B9", "subtotal": 500_000, "shipping": 0, "voucher": "true"},
            {"id": "B10", "subtotal": 500_000, "shipping": 0, "voucher": 1},
            {"id": "B11", "subtotal": 500_000, "shipping": 0},
            {"id": "B12", "subtotal": 500_000, "shipping": 1_000_000_001, "voucher": False},
            {"id": "B13", "subtotal": 500_000, "shipping": 30_000.0, "voucher": False},
            {"id": "B14", "subtotal": 500_000, "shipping": "30000", "voucher": False},
            {"id": "B15", "subtotal": 500_000, "shipping": None, "voucher": False},
            {"id": "B16", "subtotal": 500_000, "shipping": 0, "voucher": None},
            {"id": "B17", "subtotal": 500_000, "shipping": 0, "voucher": 0},
            {"id": "", "subtotal": 500_000, "shipping": 0, "voucher": False},
            "not-a-dict",
        ]
        for bad_item in bad_items:
            expected_id = bad_item["id"] if isinstance(bad_item, dict) else None
            with self.subTest(bad_item=bad_item):
                batch = [bad_item, {"id": "OK", "subtotal": 500_000, "shipping": 10_000, "voucher": False}]
                out = run_cli("v1.py", batch, use_file=False)
                self.assertEqual(out[0], {"id": expected_id, "error": "INVALID_INPUT"})
                self.assertEqual(out[1]["total"], 455_000)


class TestPart3V2(unittest.TestCase):
    def test_v2_sample_cli(self) -> None:
        sample = json.loads((BASE_DIR / "sample_v2.json").read_text(encoding="utf-8"))
        expected = [
            {"id": "S1", "automatic_discount": 0, "voucher_discount": 0, "shipping": 30000, "total": 30000},
            {"id": "S2", "automatic_discount": 0, "voucher_discount": 0, "shipping": 30000, "total": 30000},
            {"id": "S3", "automatic_discount": 0, "voucher_discount": 0, "shipping": 30000, "total": 30001},
        ]
        self.assertEqual(run_cli("v2.py", sample, use_file=True), expected)
        self.assertEqual(run_cli("v2.py", sample, use_file=False), expected)

    def test_v2_matches_v1_when_eligible_equals_subtotal(self) -> None:
        subtotals = [
            0, 1, 460_000, 460_001, 694_999, 695_000, 727_272, 727_273,
            800_000, 989_999, 990_000, 1_026_666, 1_026_667, 2_500_000,
        ]
        for subtotal in subtotals:
            for voucher in (False, True):
                with self.subTest(subtotal=subtotal, voucher=voucher):
                    r1 = v1.solve({"id": "EQ", "subtotal": subtotal, "shipping": 35_000, "voucher": voucher})
                    r2 = v2.solve(
                        {"id": "EQ", "subtotal": subtotal, "shipping": 35_000, "voucher": voucher, "eligible": subtotal}
                    )
                    self.assertEqual(r2, r1)

    def test_v2_partial_eligible_rules(self) -> None:
        cases = [
            # subtotal >= 990,000 grants free shipping even when eligible < 990,000 (or 0)
            (1_000_000, 40_000, True, 0, 0, 0, 0, 1_000_000),
            (1_000_000, 40_000, True, 460_000, 0, 0, 0, 1_000_000),
            (1_000_000, 40_000, True, 460_001, 50_600, 0, 0, 949_400),
            (1_000_000, 40_000, True, 694_999, 76_449, 0, 0, 923_551),
            (1_000_000, 40_000, True, 695_000, 76_450, 27_800, 0, 895_750),
            # Discounts + 15% combined cap use eligible (700,000), not subtotal (1,200,000)
            (1_200_000, 40_000, True, 700_000, 77_000, 28_000, 0, 1_095_000),
            # Free shipping still requires subtotal >= 990,000
            (989_999, 30_000, True, 989_999, 80_000, 68_499, 30_000, 871_500),
        ]
        for subtotal, shipping, voucher, eligible, exp_auto, exp_voucher, exp_ship, exp_total in cases:
            with self.subTest(subtotal=subtotal, eligible=eligible):
                res = v2.solve(
                    {
                        "id": "E",
                        "subtotal": subtotal,
                        "shipping": shipping,
                        "voucher": voucher,
                        "eligible": eligible,
                    }
                )
                self.assertEqual(
                    res,
                    {
                        "id": "E",
                        "automatic_discount": exp_auto,
                        "voucher_discount": exp_voucher,
                        "shipping": exp_ship,
                        "total": exp_total,
                    },
                )

    def test_v2_invalid_and_missing_eligible(self) -> None:
        for bad_eligible in (-1, 500_001, True, False, 100.5, "500000", None):
            with self.subTest(eligible=bad_eligible):
                res = v2.solve(
                    {"id": "BE", "subtotal": 500_000, "shipping": 10_000, "voucher": False, "eligible": bad_eligible}
                )
                self.assertEqual(res, {"id": "BE", "error": "INVALID_INPUT"})

        self.assertEqual(
            v2.solve({"id": "ME", "subtotal": 500_000, "shipping": 10_000, "voucher": False}),
            {"id": "ME", "error": "INVALID_INPUT"},
        )

    def test_v2_cli_batch_isolation(self) -> None:
        batch = [
            {"id": "V_NEG", "subtotal": 500_000, "shipping": 10_000, "voucher": False, "eligible": -1},
            {"id": "V_OVER", "subtotal": 500_000, "shipping": 10_000, "voucher": False, "eligible": 500_001},
            {"id": "V_BOOL", "subtotal": 500_000, "shipping": 10_000, "voucher": False, "eligible": True},
            {"id": "V_MISS", "subtotal": 500_000, "shipping": 10_000, "voucher": False},
            {"id": "V_OK", "subtotal": 1_000_000, "shipping": 30_000, "voucher": True, "eligible": 700_000},
        ]
        out = run_cli("v2.py", batch, use_file=False)
        self.assertEqual(out[0], {"id": "V_NEG", "error": "INVALID_INPUT"})
        self.assertEqual(out[1], {"id": "V_OVER", "error": "INVALID_INPUT"})
        self.assertEqual(out[2], {"id": "V_BOOL", "error": "INVALID_INPUT"})
        self.assertEqual(out[3], {"id": "V_MISS", "error": "INVALID_INPUT"})
        self.assertEqual(
            out[4],
            {"id": "V_OK", "automatic_discount": 77_000, "voucher_discount": 28_000, "shipping": 0, "total": 895_000},
        )


class TestInvariants(unittest.TestCase):
    def test_randomized_invariants_and_decimal_crosscheck(self) -> None:
        rng = random.Random(42)
        for idx in range(500):
            subtotal = (
                rng.randint(0, 2_500_000)
                if idx < 450
                else rng.randint(2_500_001, 1_000_000_000)
            )
            shipping = rng.randint(0, 100_000)
            voucher = rng.choice([False, True])
            eligible = subtotal if idx % 5 == 0 else rng.randint(0, subtotal)

            r1 = v1.solve({"id": f"F{idx}", "subtotal": subtotal, "shipping": shipping, "voucher": voucher})
            r2 = v2.solve(
                {
                    "id": f"F{idx}",
                    "subtotal": subtotal,
                    "shipping": shipping,
                    "voucher": voucher,
                    "eligible": eligible,
                }
            )
            r2_eq = v2.solve(
                {
                    "id": f"F{idx}",
                    "subtotal": subtotal,
                    "shipping": shipping,
                    "voucher": voucher,
                    "eligible": subtotal,
                }
            )
            self.assertEqual(r2_eq, r1)

            for label, res, base in (("v1", r1, subtotal), ("v2", r2, eligible)):
                exp_auto = min(int(Decimal(base) * Decimal("0.11")), 80_000) if base > 460_000 else 0
                exp_ship = 0 if subtotal >= 990_000 else shipping
                exp_cap = int(Decimal(base) * Decimal("0.15"))
                exp_voucher = (
                    min(74_000, max(0, exp_cap - exp_auto))
                    if (voucher and base >= 695_000)
                    else 0
                )
                exp_total = subtotal - exp_auto - exp_voucher + exp_ship

                self.assertEqual(res["automatic_discount"], exp_auto, label)
                self.assertEqual(res["voucher_discount"], exp_voucher, label)
                self.assertEqual(res["shipping"], exp_ship, label)
                self.assertEqual(res["total"], exp_total, label)
                self.assertTrue(0 <= res["automatic_discount"] <= 80_000)
                self.assertTrue(0 <= res["voucher_discount"] <= 74_000)
                self.assertLessEqual(res["automatic_discount"] + res["voucher_discount"], (base * 15) // 100)
                self.assertGreaterEqual(res["total"], 0)


if __name__ == "__main__":
    unittest.main()
