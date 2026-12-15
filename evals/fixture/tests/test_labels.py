import unittest

from app import labels


class LabelTests(unittest.TestCase):
    def test_labels_are_nonempty(self):
        self.assertTrue(labels.SUBMIT_LABEL)
        self.assertEqual(labels.CANCEL_LABEL, "Cancel")


if __name__ == "__main__":
    unittest.main()
