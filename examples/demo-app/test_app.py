import unittest
from app import normalize_attachments, save_order


class OrderAttachmentTests(unittest.TestCase):
    def test_legacy_single_attachment(self):
        order = save_order("ORD-1", "invoice.pdf")
        self.assertEqual(normalize_attachments(order), ["invoice.pdf"])


if __name__ == "__main__":
    unittest.main()
