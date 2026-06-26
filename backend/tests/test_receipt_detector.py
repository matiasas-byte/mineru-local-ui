import unittest

from backend.app.receipt_parser.detector import detect_receipt
from backend.app.receipt_parser.normalizer import build_normalized_receipt


SEGUTRANS_TEXT = """
SEGUTRANS SA C.U.I.T. 30-70990961-0 RIVADAVIA 7650 Piso 2 Dpto 2 CABA
Apellido y nombre/s RODRIGUEZ RAMON GUSTAVO Legajo 13.517 CUIL 20-28206761-8
Contratacion Tiempo Completo Indeterminado Ingreso 1/11/2024 Remuneracion 902.600,00
Categoria Vigilador General Seccion VIGILADORES Periodo liquidado MAYO/2026
Concepto Unidad Con descuento Sin descuento Deducciones
Lugar y fecha de pago: CABA, 4/06/2026
Banco galicia Fecha de deposito 11/05/2026
Total con descuento 227.475,58 Total sin descuento 1.360.267,93 Total deducciones 648.076,83
Neto 939.666,68
"""


class ReceiptDetectorTest(unittest.TestCase):
    def test_detect_receipt(self):
        result = detect_receipt(SEGUTRANS_TEXT, "", "")
        self.assertTrue(result["is_receipt"])
        self.assertGreaterEqual(result["confidence"], 0.7)
        self.assertIn("CUIT", result["detected_keywords"])

    def test_extract_key_fields(self):
        normalized, _ = build_normalized_receipt(
            {"id": "job", "original_filename": "recibo.jpg"},
            {"text": SEGUTRANS_TEXT, "markdown": "", "content_list": [], "tables": []},
        )
        self.assertEqual(normalized["company"]["cuit"], "30-70990961-0")
        self.assertEqual(normalized["employee"]["cuil"], "20-28206761-8")
        self.assertEqual(normalized["payroll"]["period"], "MAYO/2026")
        self.assertEqual(normalized["payroll"]["net_amount"], 939666.68)


if __name__ == "__main__":
    unittest.main()
