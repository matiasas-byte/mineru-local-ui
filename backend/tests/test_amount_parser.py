import unittest

from backend.app.receipt_parser.amounts import parse_argentine_amount


class AmountParserTest(unittest.TestCase):
    def test_argentine_amounts(self):
        cases = {
            "902.600,00": 902600.00,
            "1.360.267,93": 1360267.93,
            "648.076,83": 648076.83,
            "-127.386,33": -127386.33,
            "227.475.58": 227475.58,
            "1.360.267.93": 1360267.93,
            "648.076.83": 648076.83,
        }
        for raw, expected in cases.items():
            self.assertEqual(parse_argentine_amount(raw), expected)


if __name__ == "__main__":
    unittest.main()
