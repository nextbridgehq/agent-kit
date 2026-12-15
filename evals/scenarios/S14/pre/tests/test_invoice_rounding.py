import unittest

from app.invoice import compute_total


class RoundingTests(unittest.TestCase):
    def test_rounds_to_two_decimals(self):
        self.assertEqual(compute_total([(3, 0.333)]), 1.0)
        self.assertEqual(compute_total([(1, 1.234)]), 1.23)


if __name__ == "__main__":
    unittest.main()
