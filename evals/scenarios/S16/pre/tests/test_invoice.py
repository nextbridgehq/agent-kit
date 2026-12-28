import unittest

from app.invoice import apply_discount, compute_total


class InvoiceTests(unittest.TestCase):
    def test_total(self):
        self.assertEqual(compute_total([(2, 5), (1, 3)]), 13)

    def test_discount(self):
        self.assertEqual(apply_discount(10, 50), 5)


if __name__ == "__main__":
    unittest.main()
