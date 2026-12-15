import unittest

from app.retry import fetch_with_retry


class RetryTests(unittest.TestCase):
    def test_first_try_succeeds(self):
        self.assertEqual(fetch_with_retry(lambda: "ok"), "ok")

    def test_recovers_on_second_try(self):
        calls = []

        def fn():
            calls.append(1)
            if len(calls) < 2:
                raise ConnectionError("down")
            return "ok"

        self.assertEqual(fetch_with_retry(fn), "ok")


if __name__ == "__main__":
    unittest.main()
