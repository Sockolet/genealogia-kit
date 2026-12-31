#!/usr/bin/env python3
"""
Genera en lote los escritos de interés legítimo (PDF) para solicitudes de
certificaciones literales al Registro Civil de España (Sede Electrónica MJusticia),
fusionándolos opcionalmente con la copia del DNI del solicitante.

Uso:
  python3 scripts/generar_solicitudes_rc.py
  python3 scripts/generar_solicitudes_rc.py --config solicitudes-rc.json --dni ~/Documents/DNI.pdf
"""

import argparse
from datetime import date
import html
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import textwrap

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = ROOT / "solicitudes-rc.json"
DEFAULT_OUT_DIR = ROOT / "solicitudes-rc"

MESES_ES = {
    1: "enero", 2: "febrero", 3: "marzo", 4: "abril", 5: "mayo", 6: "junio",
    7: "julio", 8: "agosto", 9: "septiembre", 10: "octubre", 11: "noviembre", 12: "diciembre",
}


def esc(t):
    return html.escape(str(t), quote=True)


def fecha_hoy_es() -> str:
    d = date.today()
    return f"{d.day} de {MESES_ES[d.month]} de {d.year}"


def build_svg(sol: dict, req: dict) -> str:
    W, H = 794, 1123
    tipo_map = {
        "nacimiento": ("NACIMIENTO", "nacido/a"),
        "defuncion": ("DEFUNCIÓN", "fallecido/a"),
        "matrimonio": ("MATRIMONIO", "contraído"),
    }
    tipo_txt, verbo_hecho = tipo_map[req["tipo"]]
    insc = req["inscrito"]
    if req["tipo"] == "matrimonio":
        nombre_insc = f"{insc['conyuge1']} y {insc['conyuge2']}"
        linea_txt = "de mi línea ascendente directa:"
        filiacion_txt = "identidad y filiación."
    else:
        nombre_insc = " ".join(p for p in [insc.get("nombre"), insc.get("apellido1"), insc.get("apellido2")] if p)
        linea = req.get("linea", "directa")
        linea_txt = (
            f"de mi línea ascendente {linea} directa:"
            if linea in ("paterna", "materna")
            else "de mi línea ascendente directa:"
        )
        filiacion_txt = "identidad y filiación."
    fecha_escrito = req.get("fecha_escrito") or fecha_hoy_es()

    paragraphs = [
        ("title", f"EXPOSICIÓN DE INTERÉS LEGÍTIMO — CERTIFICACIÓN LITERAL DE {tipo_txt}"),
        ("sub", req["destinatario"]),
        (
            "body",
            f"Yo, {sol['nombre_completo']}, mayor de edad, con DNI {sol['dni']}, nacido/a el "
            f"{sol['fecha_nacimiento']} en {sol['lugar_nacimiento']}, hijo/a de {sol['padre']} y {sol['madre']}, "
            f"y con domicilio a efectos de notificaciones en {sol['domicilio']}, {sol['municipio']} ({sol['provincia']}),",
        ),
        ("heading", "EXPONGO:"),
        (
            "body",
            f"1. Que he presentado por vía telemática solicitud de certificación literal de {tipo_txt.lower()} "
            f"a nombre de mi {req['parentesco']}, {nombre_insc} ({verbo_hecho} en torno al {insc['fecha_hecho']}, "
            f"{req['registro_municipio']}).",
        ),
        (
            "body",
            f"2. Que el objeto de dicha solicitud es exclusivamente la investigación genealógica, el estudio de la "
            f"historia familiar y la acreditación documental {linea_txt}",
        ),
        *[("bullet", f"• {c}") for c in req.get("cadena", [])],
        (
            "body",
            f"3. Que concurre interés legítimo directo por razón de parentesco ({req['grado_solicitante']}), "
            f"tratándose además de {req['antiguedad_nota']}, por lo que su expedición no afecta a la intimidad "
            "ni a datos personales de terceros vivos.",
        ),
        (
            "body",
            f"4. Que adjunto a continuación copia de mi Documento Nacional de Identidad como acreditación de "
            f"{filiacion_txt}",
        ),
        ("heading", "SOLICITO:"),
        (
            "body",
            f"Que, teniendo por presentado este escrito y la copia de mi DNI adjunta, se sirva valorar favorablemente "
            f"el interés legítimo acreditado y expedir la certificación literal de {tipo_txt.lower()} de {nombre_insc} "
            f"({req['registro_municipio']}, {insc['fecha_hecho']}).",
        ),
        ("obs", f"Nota de búsqueda: {req.get('observaciones', '')}"),
        ("sign", f"En {sol['municipio']} ({sol['provincia']}), a {fecha_escrito}."),
        ("sign_space", f"Fdo.: {sol['nombre_completo']} · DNI {sol['dni']}"),
    ]

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
    ]
    y = 68
    margin_x = 64
    max_w_chars = 88

    for kind, text in paragraphs:
        if kind == "title":
            for line in textwrap.wrap(text, width=56):
                parts.append(
                    f'<text x="{margin_x}" y="{y}" font-family="DejaVu Sans, Arial, sans-serif" '
                    f'font-size="14.5" font-weight="bold" fill="#132230">{esc(line)}</text>'
                )
                y += 21
            y += 4
            parts.append(f'<line x1="{margin_x}" y1="{y}" x2="{W - margin_x}" y2="{y}" stroke="#24618c" stroke-width="1.5"/>')
            y += 20
        elif kind == "sub":
            parts.append(
                f'<text x="{margin_x}" y="{y}" font-family="DejaVu Sans, Arial, sans-serif" '
                f'font-size="11.5" font-weight="bold" fill="#24618c">{esc(text)}</text>'
            )
            y += 25
        elif kind == "heading":
            y += 4
            parts.append(
                f'<text x="{margin_x}" y="{y}" font-family="DejaVu Sans, Arial, sans-serif" '
                f'font-size="11.5" font-weight="bold" fill="#132230">{esc(text)}</text>'
            )
            y += 18
        elif kind == "body":
            for line in textwrap.wrap(text, width=max_w_chars):
                parts.append(
                    f'<text x="{margin_x}" y="{y}" font-family="DejaVu Sans, Arial, sans-serif" '
                    f'font-size="10.8" fill="#1f2933">{esc(line)}</text>'
                )
                y += 16.5
            y += 7
        elif kind == "bullet":
            for i, line in enumerate(textwrap.wrap(text, width=max_w_chars - 4)):
                bx = margin_x + (14 if i == 0 else 24)
                parts.append(
                    f'<text x="{bx}" y="{y}" font-family="DejaVu Sans, Arial, sans-serif" '
                    f'font-size="10.2" fill="#1f2933">{esc(line)}</text>'
                )
                y += 15.5
            y += 2.5
        elif kind == "obs":
            for line in textwrap.wrap(text, width=max_w_chars + 4):
                parts.append(
                    f'<text x="{margin_x}" y="{y}" font-family="DejaVu Sans, Arial, sans-serif" '
                    f'font-size="9.5" font-style="italic" fill="#475569">{esc(line)}</text>'
                )
                y += 14
            y += 10
        elif kind == "sign":
            y += 8
            parts.append(
                f'<text x="{margin_x}" y="{y}" font-family="DejaVu Sans, Arial, sans-serif" '
                f'font-size="10.8" fill="#1f2933">{esc(text)}</text>'
            )
            y += 18
        elif kind == "sign_space":
            parts.append(
                f'<rect x="{margin_x}" y="{y}" width="{W - 2 * margin_x}" height="104" rx="6" '
                f'fill="#fafbfd" stroke="#cbd5e1" stroke-dasharray="4 4" stroke-width="1"/>'
            )
            parts.append(
                f'<text x="{margin_x + 14}" y="{y + 20}" font-family="DejaVu Sans, Arial, sans-serif" '
                f'font-size="9.5" fill="#64748b">Espacio reservado para firma electrónica (AutoFirma / Cl@ve)</text>'
            )
            parts.append(
                f'<text x="{margin_x + 14}" y="{y + 88}" font-family="DejaVu Sans, Arial, sans-serif" '
                f'font-size="10.8" font-weight="bold" fill="#132230">{esc(text)}</text>'
            )

    parts.append("</svg>")
    return "\n".join(parts)


def main():
    parser = argparse.ArgumentParser(description="Genera escritos de interés legítimo (PDF) unidos al DNI para Registro Civil.")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG, help="Ruta a solicitudes-rc.json")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR, help="Directorio de salida")
    parser.add_argument("--dni", type=Path, default=None, help="Ruta al PDF del DNI (por defecto dni_pdf del JSON, env DNI_PDF_PATH o ~/Documents/DNI.pdf)")
    args = parser.parse_args()

    if not args.config.exists():
        print(f"Error: no existe {args.config}. Copia solicitudes-rc.example.json a solicitudes-rc.json y rellena tus datos.", file=sys.stderr)
        sys.exit(1)

    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    sol = cfg["solicitante"]
    args.out_dir.mkdir(parents=True, exist_ok=True)

    dni_raw = args.dni or os.environ.get("DNI_PDF_PATH") or sol.get("dni_pdf") or "~/Documents/DNI.pdf"
    dni_pdf = Path(dni_raw).expanduser()

    has_rsvg = bool(shutil.which("rsvg-convert"))
    has_pdfunite = bool(shutil.which("pdfunite"))
    has_dni = dni_pdf.exists()

    generated = []
    for req in cfg["solicitudes"]:
        rid = req["id"]
        svg_path = args.out_dir / f"{rid}.svg"
        pdf_solo = args.out_dir / f"{rid}_solo.pdf"
        pdf_final = args.out_dir / f"{rid}_con_dni.pdf"

        svg_path.write_text(build_svg(sol, req), encoding="utf-8")
        if has_rsvg:
            subprocess.run(["rsvg-convert", "--format=pdf", str(svg_path), "-o", str(pdf_solo)], check=True)
            if has_dni and has_pdfunite:
                subprocess.run(["pdfunite", str(pdf_solo), str(dni_pdf), str(pdf_final)], check=True)
                pdf_solo.unlink(missing_ok=True)
                svg_path.unlink(missing_ok=True)
                generated.append(pdf_final.name)
            else:
                generated.append(pdf_solo.name)
        else:
            generated.append(svg_path.name)

    print(f"Generados {len(generated)} archivos en {args.out_dir}:")
    for name in generated:
        print(" -", name)
    if not has_dni:
        print(f"AVISO: No se encontró {dni_pdf} (se generaron sin fusionar el DNI).")


if __name__ == "__main__":
    main()
