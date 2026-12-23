import unittest

from python.runner.common import record_key, sales_preview


class SalesPreviewTests(unittest.TestCase):
    def setUp(self):
        self.row = dict(transaction_id="T1", transaction_ts="2026-10-16 00:00:00",
                        store_id="S1", product_id="P1", quantity="2", unit_price="100",
                        discount_pct="0.1", gross_amount="200", net_amount="180",
                        channel="Web", payment_method="Card")

    def check_error(self, field, value, expected):
        self.assertIn(expected, sales_preview({**self.row, field: value}))

    def test_valid(self):
        self.assertEqual(sales_preview(self.row), [])

    def test_required_key(self):
        self.check_error("product_id", "", "REQUIRED_KEY")

    def test_invalid_date(self):
        self.check_error("transaction_ts", "2026-02-31 00:00:00", "INVALID_DATE")

    def test_quantity(self):
        self.check_error("quantity", "0", "INVALID_QUANTITY")

    def test_discount(self):
        self.check_error("discount_pct", "1.25", "INVALID_AMOUNT")

    def test_numeric(self):
        self.check_error("unit_price", "NaN", "INVALID_NUMBER")

    def test_channel(self):
        self.check_error("channel", "Unknown", "INVALID_CHANNEL")

    def test_payment(self):
        self.check_error("payment_method", "Unknown", "INVALID_PAYMENT")

    def test_amount(self):
        self.check_error("net_amount", "100", "AMOUNT_MISMATCH")

    def test_identity(self):
        key = record_key("b", "sales", "hash", 1)
        self.assertEqual(key, record_key("b", "sales", "hash", 1))
        self.assertNotEqual(key, record_key("b", "sales", "hash", 2))
        with self.assertRaises(ValueError):
            record_key("b", "sales", "hash", 0)
