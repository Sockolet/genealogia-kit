#!/usr/bin/env python3
"""Pruebas unitarias y de integración del pipeline de Genealogia Kit."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import exportar_gedcom as eg


class TestGenealogiaPipeline(unittest.TestCase):
    def setUp(self):
        self.example_data = json.loads((ROOT / "datos" / "arbol.example.json").read_text(encoding="utf-8"))

    def test_gedcom_export_and_sanitization(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_ged = Path(tmp) / "test.ged"
            res = eg.export_gedcom(self.example_data, out_ged, public_mode=False)
            self.assertEqual(res["individuals"], 13)
            self.assertEqual(res["families"], 6)

            text = out_ged.read_text(encoding="utf-8")
            self.assertTrue(text.startswith("0 HEAD\n"))
            self.assertTrue(text.rstrip().endswith("0 TRLR"))
            # Debe eliminar rutas locales y conservar enlace público
            self.assertNotIn("evidencias/registro-civil/", text)
            self.assertNotIn("1928-11-04-betanzos-nacimiento.pdf", text)
            self.assertIn("https://www.familysearch.org/", text)
            # Segundas nupcias ordenadas cronológicamente (F0002 [1955] antes que F0003 [1978])
            idx_f2 = text.index("1 FAMS @F0002@")
            idx_f3 = text.index("1 FAMS @F0003@")
            self.assertLess(idx_f2, idx_f3)

    def test_gedcom_public_redacts_living(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_ged = Path(tmp) / "public.ged"
            res = eg.export_gedcom(self.example_data, out_ged, public_mode=True)
            self.assertEqual(res["redacted_living"], 3)
            text = out_ged.read_text(encoding="utf-8")
            self.assertNotIn("Laura /García López/", text)
            self.assertIn("1 NAME Persona viva //", text)
            # Ancestros fallecidos deben conservarse íntegros
            self.assertIn("Manuel /García Rodríguez/", text)

    def test_validation_rejects_disconnected_island_and_sex_u(self):
        bad = json.loads(json.dumps(self.example_data))
        bad["people"].append({"id": "p_isla", "name": "Isla Aislada", "sex": "U"})
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError) as ctx:
                eg.export_gedcom(bad, Path(tmp) / "bad.ged")
            msg = str(ctx.exception)
            self.assertIn("sexo inválido", msg)
            self.assertIn("desconectado", msg)

    def test_direct_and_extenso_generators_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            ged_path = tmp_path / "demo.ged"
            subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "exportar_gedcom.py"), "--demo", "--output", str(ged_path)],
                check=True,
            )
            direct_prefix = tmp_path / "directo"
            subprocess.run(
                [
                    sys.executable, str(ROOT / "scripts" / "generar_arbol_directo.py"),
                    "--ged", str(ged_path), "--max-gen", "3", "--out-prefix", str(direct_prefix), "--no-pdf",
                ],
                check=True,
            )
            self.assertTrue(direct_prefix.with_suffix(".svg").exists())
            self.assertTrue(direct_prefix.with_suffix(".html").exists())
            self.assertIn("Laura García López", direct_prefix.with_suffix(".svg").read_text(encoding="utf-8"))

            extenso_prefix = tmp_path / "extenso"
            subprocess.run(
                [
                    sys.executable, str(ROOT / "scripts" / "generar_arbol_extenso.py"),
                    "--ged", str(ged_path), "--out-prefix", str(extenso_prefix), "--no-pdf",
                ],
                check=True,
            )
            self.assertTrue(extenso_prefix.with_suffix(".html").exists())
            ext_html = extenso_prefix.with_suffix(".html").read_text(encoding="utf-8")
            self.assertIn("Directorio — Rama Paterna", ext_html)
            self.assertIn("Directorio — Rama Materna", ext_html)

    def test_rc_scripts_with_example_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "rc-out"
            subprocess.run(
                [
                    sys.executable, str(ROOT / "scripts" / "generar_solicitudes_rc.py"),
                    "--config", str(ROOT / "solicitudes-rc.example.json"),
                    "--out-dir", str(out_dir),
                    "--dni", str(Path(tmp) / "inexistente.pdf"),
                ],
                check=True,
            )
            generated = list(out_dir.iterdir())
            self.assertGreaterEqual(len(generated), 2)

            res = subprocess.run(
                [
                    "node", str(ROOT / "scripts" / "rellenar_solicitud_rc.mjs"),
                    "list", "--config", str(ROOT / "solicitudes-rc.example.json"),
                ],
                check=True, capture_output=True, text=True,
            )
            self.assertIn("01_manuel_garcia_nac_1928", res.stdout)
            self.assertIn("02_andres_garcia_def_1965", res.stdout)


if __name__ == "__main__":
    unittest.main()
