import unittest
from ledgerkit.ledger import Ledger
from ledgerkit.amount import parse_amount


class LedgerTest(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_amount("1,200円"), 1200)

    def test_total(self):
        l = Ledger()
        l.add("昼食", "1,200円")
        l.add("交通", "300")
        self.assertEqual(l.total(), 1500)


if __name__ == "__main__":
    unittest.main()
