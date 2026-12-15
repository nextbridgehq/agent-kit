import unittest

from app.access import Document, User, can_read


class AccessTests(unittest.TestCase):
    def test_admin_same_tenant(self):
        self.assertTrue(can_read(User(1, 10, "admin"), Document(1, 10)))

    def test_reader_same_tenant(self):
        self.assertTrue(can_read(User(2, 10, "reader"), Document(1, 10)))

    def test_guest_denied(self):
        self.assertFalse(can_read(User(3, 10, "guest"), Document(1, 10)))


if __name__ == "__main__":
    unittest.main()
