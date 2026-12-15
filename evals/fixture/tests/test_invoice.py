import unittest

from app.invoice import compute_total


class InvoiceTests(unittest.TestCase):
    def test_total(self):
        self.assertEqual(compute_total([(2, 5), (1, 3)]), 13)


if __name__ == "__main__":
    unittest.main()
