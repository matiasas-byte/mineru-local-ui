import unittest

from backend.app.receipt_parser.concept_parser import parse_concepts


SEGUTRANS_CONCEPTS = """
1 SUELDO BASICO 902.600,00
2 ANTIGUEDAD 1,00 9.026,00
71 PRESENTISMO 165.000,00
80 HORAS EXTRA 50% 4,00 26.036,54
81 HORAS FERIADO NACIONAL 8,00 34.715,38
8200 SUMA REMUNERATIVA -909.902,34
200 JUBILACION LEY 20.744 11,00 25.022,31
201 I.N.S.S.J.P. Ley 19.032 3,00 6.824,27
213 OS PETROLEROS 3,00 34.121,34
1131 O.S.S/ADICIONAL NR 3,00 900,00
1000 VIATICOS CCT 487.000,00
1130 SUMA NO REM.ACDO UPSRA 2022/23 30.000,00
1200 VIATICOS POR OBJETIVO 14,00 60.751,92
8201 SUMA NO REMUNERATIVA 909.902,34
8202 DTO.APC L.24013 -127.386,33
800 ANTICIPO DE HABERES 200.000,00
810 EMBARGO JUDICIAL -1- 194.875,58
830 RETENCION PRESTAMO FINANCIERO 186.333,33
"""


class ConceptParserTest(unittest.TestCase):
    def test_parse_segutrans_concepts(self):
        concepts = parse_concepts(SEGUTRANS_CONCEPTS, [])
        self.assertEqual(len(concepts), 18)
        sueldo = concepts[0]
        self.assertEqual(sueldo["code"], "1")
        self.assertEqual(sueldo["description"], "SUELDO BASICO")
        self.assertEqual(sueldo["with_discount"], 902600.00)
        jubilacion = next(concept for concept in concepts if concept["code"] == "200")
        self.assertEqual(jubilacion["unit"], 11.00)
        self.assertEqual(jubilacion["deduction"], 25022.31)
        viaticos = next(concept for concept in concepts if concept["code"] == "1000")
        self.assertEqual(viaticos["without_discount"], 487000.00)


if __name__ == "__main__":
    unittest.main()
