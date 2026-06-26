import unittest

from backend.app.receipt_parser.validators import validate_receipt


class ReceiptValidatorTest(unittest.TestCase):
    def test_math_validation_ok(self):
        payroll = {
            "total_with_discount": 227475.58,
            "total_without_discount": 1360267.93,
            "total_deductions": 648076.83,
            "net_amount": 939666.68,
        }
        report = validate_receipt(payroll, [])
        self.assertEqual(report["math_check"]["expected_net"], 939666.68)
        self.assertEqual(report["math_check"]["difference"], 0.0)
        self.assertEqual(report["math_check"]["status"], "ok")


if __name__ == "__main__":
    unittest.main()
