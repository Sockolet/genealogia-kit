#!/usr/bin/env python3
"""
Genera el árbol genealógico DIRECTO (sin ramas paralelas ni colaterales)
leyendo un archivo GEDCOM 5.5.1 (`salida/arbol.ged`).

Soporta:
  - Modo completo (por defecto): desde Gen 0 hasta la generación más lejana documentada.
  - Modo compacto (`--max-gen 5`): pedigrí clásico de 6 generaciones (titular -> choznos).

Salidas:
  - <out-prefix>.svg
  - <out-prefix>.html (visor interactivo con zoom, pan y buscador en vivo)
  - <out-prefix>.pdf  (si chromium o rsvg-convert están instalados)
"""

import argparse
from collections import deque
from datetime import date
import html
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_GED = ROOT / "salida" / "arbol.ged"
DEFAULT_PREFIX = ROOT / "salida" / "arbol-directo"

MONTHS_ES = {
    "JAN": "01", "FEB": "02", "MAR": "03", "APR": "04",
    "MAY": "05", "JUN": "06", "JUL": "07", "AUG": "08",
    "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12",
}

GEN_TITLES = [
    ("Gen 0", "Titular"),
    ("Gen 1", "Padres"),
    ("Gen 2", "Abuelos"),
    ("Gen 3", "Bisabuelos"),
    ("Gen 4", "Tatarabuelos"),
    ("Gen 5", "Choznos"),
    ("Gen 6", "6.ª generación"),
    ("Gen 7", "7.ª generación"),
    ("Gen 8", "8.ª generación"),
    ("Gen 9", "9.ª generación"),
    ("Gen 10", "10.ª generación"),
    ("Gen 11", "11.ª generación"),
    ("Gen 12", "12.ª generación"),
]


def parse_gedcom(path: Path):
    lines = path.read_text(encoding="utf-8").splitlines()
    indis, fams = {}, {}
    cur_type = cur_id = cur_sub = None
    cur_note_idx = None

    for raw in lines:
        m = re.match(r"^(\d+)\s+(?:(@[^@]+@)\s+)?([A-Z0-9_]+)(?:\s+(.*))?$", raw)
        if not m:
            continue
        lvl = int(m.group(1))
        xref, tag, val = m.group(2), m.group(3), (m.group(4) or "").strip()

        if lvl == 0:
            cur_sub = None
            cur_note_idx = None
            if xref and tag == "INDI":
                cur_type, cur_id = "INDI", xref
                indis[xref] = {
                    "id": xref, "name": "", "sex": "",
                    "birt": {"date": "", "plac": ""},
                    "deat": {"date": "", "plac": ""},
                    "occu": "", "famc": [], "fams": [],
                    "notes": [], "sources": [],
                }
            elif xref and tag == "FAM":
                cur_type, cur_id = "FAM", xref
                fams[xref] = {"id": xref, "husb": None, "wife": None, "chil": [], "marr": {"date": "", "plac": ""}}
            else:
                cur_type = cur_id = None
            continue

        if cur_type == "INDI" and cur_id:
            p = indis[cur_id]
            if lvl == 1:
                cur_sub, cur_note_idx = tag, None
                if tag == "NAME":
                    p["name"] = val.replace("/", "").strip()
                elif tag == "SEX":
                    p["sex"] = val
                elif tag == "OCCU":
                    p["occu"] = val
                elif tag == "FAMC":
                    p["famc"].append(val)
                elif tag == "FAMS":
                    p["fams"].append(val)
                elif tag == "NOTE":
                    p["notes"].append(val)
                    cur_note_idx = len(p["notes"]) - 1
                elif tag == "SOUR":
                    p["sources"].append(val)
            elif lvl == 2:
                if cur_sub in ("BIRT", "DEAT") and tag in ("DATE", "PLAC"):
                    p[cur_sub.lower()][tag.lower()] = val
                elif cur_sub == "NOTE" and cur_note_idx is not None:
                    if tag == "CONT":
                        p["notes"][cur_note_idx] += "\n" + val
                    elif tag == "CONC":
                        p["notes"][cur_note_idx] += val
                elif cur_sub == "SOUR" and tag == "TITL" and p["sources"]:
                    p["sources"][-1] = val
        elif cur_type == "FAM" and cur_id:
            f = fams[cur_id]
            if lvl == 1:
                cur_sub = tag
                if tag == "HUSB":
                    f["husb"] = val
                elif tag == "WIFE":
                    f["wife"] = val
                elif tag == "CHIL":
                    f["chil"].append(val)
            elif lvl == 2 and cur_sub == "MARR" and tag in ("DATE", "PLAC"):
                f["marr"][tag.lower()] = val

    return indis, fams


def fmt_date(d: str) -> str:
    if not d:
        return ""
    s = d.strip()
    prefix = ""
    for kw, sym in (("ABT ", "~"), ("BEF ", "<"), ("AFT ", ">"), ("EST ", "~"), ("CAL ", "~")):
        if s.upper().startswith(kw):
            prefix = sym
            s = s[len(kw):].strip()
            break
    m = re.match(r"^(\d{1,2})\s+([A-Z]{3})\s+(\d{4})$", s)
    if m:
        day, mon, yr = int(m.group(1)), MONTHS_ES.get(m.group(2), m.group(2)), m.group(3)
        return f"{prefix}{day:02d}/{mon}/{yr}"
    m = re.match(r"^([A-Z]{3})\s+(\d{4})$", s)
    if m:
        mon, yr = MONTHS_ES.get(m.group(1), m.group(1)), m.group(2)
        return f"{prefix}{mon}/{yr}"
    return f"{prefix}{s}"


def short_place(plac: str) -> str:
    if not plac:
        return ""
    parts = [x.strip() for x in plac.split(",") if x.strip()]
    while parts and parts[-1] in ("España", "Spain"):
        parts.pop()
    parts = [x for x in parts if not x.isdigit()]
    if not parts:
        return ""
    txt = ", ".join(parts[:2]) if len(parts) >= 2 else parts[0]
    if len(txt) > 34:
        txt = parts[0][:34]
    return txt


def truncate(text: str, max_len: int) -> str:
    if len(text) <= max_len:
        return text
    return text[: max_len - 1].rstrip() + "…"


def classify_node_kind(ahn: int, p: dict) -> str:
    if ahn == 1:
        return "root"
    notes_low = " ".join(p["notes"]).lower()
    if "inclusa" in notes_low or "desconocid" in notes_low or "sin filiación" in notes_low:
        return "unknown"
    if "[hipótesis" in notes_low or "hipótesis" in notes_low:
        return "hyp"
    if "[documentado en prensa" in notes_low or "prensa" in notes_low:
        return "press"
    return "doc"


def extract_direct_tree(indis, fams, root_id="@I0001@", max_gen=None):
    """Extrae el árbol estricto de ancestros directos con numeración Ahnentafel."""
    if root_id not in indis:
        raise KeyError(f"No se encontró el nodo raíz {root_id} en el GEDCOM.")

    nodes = {}
    q = deque([(root_id, 1, 0, "raiz")])
    while q:
        pid, ahn, gen, side = q.popleft()
        p = indis[pid]
        father_ahn = mother_ahn = None
        if max_gen is None or gen < max_gen:
            for fid in p["famc"]:
                f = fams.get(fid)
                if not f:
                    continue
                if f["husb"] and f["husb"] in indis:
                    father_ahn = ahn * 2
                    next_side = "paterna" if ahn == 1 else side
                    q.append((f["husb"], father_ahn, gen + 1, next_side))
                if f["wife"] and f["wife"] in indis:
                    mother_ahn = ahn * 2 + 1
                    next_side = "materna" if ahn == 1 else side
                    q.append((f["wife"], mother_ahn, gen + 1, next_side))

        b_dt = fmt_date(p["birt"]["date"])
        d_dt = fmt_date(p["deat"]["date"])
        if b_dt and d_dt:
            dates_line = f"{b_dt} – † {d_dt}"
        elif b_dt:
            dates_line = f"n. {b_dt}"
        elif d_dt:
            dates_line = f"† {d_dt}"
        else:
            dates_line = ""

        plac = short_place(p["birt"]["plac"]) or short_place(p["deat"]["plac"])
        if not plac and p["occu"]:
            plac = truncate(p["occu"], 34)

        nodes[ahn] = {
            "ahn": ahn,
            "pid": pid,
            "gen": gen,
            "side": side,
            "kind": classify_node_kind(ahn, p),
            "name": p["name"] or pid,
            "sex": p["sex"],
            "dates": dates_line,
            "place": plac,
            "father": father_ahn,
            "mother": mother_ahn,
            "notes": p["notes"],
        }

    return nodes


def assign_layout(nodes):
    card_w = 242
    card_h = 66
    col_gap = 48
    row_gap = 12
    pad_x = 28
    pad_top = 86
    pad_bottom = 36

    leaf_index = 0
    y_pos = {}

    def place(ahn):
        nonlocal leaf_index
        n = nodes[ahn]
        parents = [p for p in (n["father"], n["mother"]) if p in nodes]
        if not parents:
            y = pad_top + leaf_index * (card_h + row_gap)
            leaf_index += 1
            y_pos[ahn] = y
            return y
        ys = [place(p) for p in parents]
        y = sum(ys) / len(ys)
        y_pos[ahn] = y
        return y

    place(1)

    max_gen = max(n["gen"] for n in nodes.values())
    coords = {}
    for ahn, n in nodes.items():
        x = pad_x + n["gen"] * (card_w + col_gap)
        coords[ahn] = (x, y_pos[ahn])

    total_w = pad_x * 2 + (max_gen + 1) * card_w + max_gen * col_gap
    total_h = max(240, pad_top + leaf_index * (card_h + row_gap) - row_gap + pad_bottom)
    return coords, total_w, total_h, card_w, card_h, col_gap, pad_x, max_gen


def build_svg(nodes):
    esc = html.escape
    coords, total_w, total_h, card_w, card_h, col_gap, pad_x, max_gen = assign_layout(nodes)

    palette = {
        "root":    ("#eff6ff", "#1d4ed8", "#1e3a8a", ""),
        "doc":     ("#ffffff", "#0f766e", "#0f172a", ""),
        "press":   ("#f0fdfa", "#0e7490", "#134e4a", ""),
        "hyp":     ("#fff7ed", "#c2410c", "#7c2d12", "4 3"),
        "unknown": ("#f8fafc", "#64748b", "#475569", "3 3"),
    }

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {total_w:.0f} {total_h:.0f}" '
        f'width="{total_w:.0f}" height="{total_h:.0f}" font-family="DejaVu Sans, Arial, sans-serif">',
        "<defs>",
        '  <filter id="sh" x="-4%" y="-6%" width="108%" height="118%">',
        '    <feDropShadow dx="0" dy="1.5" stdDeviation="2" flood-color="#0f172a" flood-opacity="0.08"/>',
        "  </filter>",
        "</defs>",
        f'<rect x="0" y="0" width="{total_w:.0f}" height="{total_h:.0f}" fill="#f8fafc"/>',
    ]

    for g in range(max_gen + 1):
        gx = pad_x + g * (card_w + col_gap)
        if g % 2 == 1:
            parts.append(
                f'<rect x="{gx - col_gap / 2:.1f}" y="0" width="{card_w + col_gap:.1f}" '
                f'height="{total_h:.0f}" fill="#f1f5f9" fill-opacity="0.55"/>'
            )
        gen_tag, gen_lbl = GEN_TITLES[g] if g < len(GEN_TITLES) else (f"Gen {g}", f"{g}.ª gen.")
        cnt = sum(1 for n in nodes.values() if n["gen"] == g)
        parts.append(
            f'<rect x="{gx:.1f}" y="18" width="{card_w}" height="46" rx="8" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>'
            f'<text x="{gx + card_w / 2:.1f}" y="38" text-anchor="middle" font-size="11.5" font-weight="bold" fill="#0f172a">{esc(gen_tag)} · {esc(gen_lbl)}</text>'
            f'<text x="{gx + card_w / 2:.1f}" y="54" text-anchor="middle" font-size="9.5" fill="#64748b">{cnt} persona(s)</text>'
        )

    # Conectores ortogonales
    for ahn, n in nodes.items():
        parents = [p for p in (n["father"], n["mother"]) if p in nodes]
        if not parents:
            continue
        cx, cy = coords[ahn]
        x1 = cx + card_w
        y1 = cy + card_h / 2
        mx = x1 + col_gap * 0.45
        p_ys = [coords[p][1] + card_h / 2 for p in parents]
        p_x = coords[parents[0]][0]
        stroke = "#2563eb" if n["side"] == "paterna" else ("#0d9488" if n["side"] == "materna" else "#475569")

        parts.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{mx:.1f}" y2="{y1:.1f}" stroke="{stroke}" stroke-width="1.5" stroke-opacity="0.65"/>')
        y_min = min([y1] + p_ys)
        y_max = max([y1] + p_ys)
        if y_max > y_min:
            parts.append(f'<line x1="{mx:.1f}" y1="{y_min:.1f}" x2="{mx:.1f}" y2="{y_max:.1f}" stroke="{stroke}" stroke-width="1.5" stroke-opacity="0.65"/>')
        for py in p_ys:
            parts.append(f'<line x1="{mx:.1f}" y1="{py:.1f}" x2="{p_x:.1f}" y2="{py:.1f}" stroke="{stroke}" stroke-width="1.5" stroke-opacity="0.65"/>')

    # Tarjetas
    for ahn in sorted(nodes):
        n = nodes[ahn]
        x, y = coords[ahn]
        bg, border, title_col, dash = palette[n["kind"]]
        accent = "#2563eb" if n["side"] == "paterna" else ("#0d9488" if n["side"] == "materna" else "#1d4ed8")
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        search_txt = esc(f"{n['name']} {n['dates']} {n['place']} #{ahn}")
        ahn_lbl = f"#{ahn}"
        bw = max(len(ahn_lbl) * 6.2 + 10, 26)

        parts.append(f'<g class="node-card" data-ahn="{ahn}" data-search="{search_txt}" transform="translate({x:.1f},{y:.1f})">')
        parts.append(
            f'  <rect width="{card_w}" height="{card_h}" rx="7" fill="{bg}" stroke="{border}" stroke-width="1.4"{dash_attr} filter="url(#sh)"/>'
            f'  <rect width="5" height="{card_h}" rx="2" fill="{accent}"/>'
            f'  <rect x="{card_w - bw - 7:.1f}" y="6" width="{bw:.1f}" height="15" rx="4" fill="#f8fafc" stroke="#cbd5e1" stroke-width="0.8"/>'
            f'  <text x="{card_w - bw / 2 - 7:.1f}" y="16.5" text-anchor="middle" font-size="8.5" font-weight="bold" fill="#475569">{ahn_lbl}</text>'
            f'  <text x="12" y="21" font-size="11.2" font-weight="bold" fill="{title_col}">{esc(truncate(n["name"], 26))}</text>'
        )
        if n["dates"]:
            parts.append(f'  <text x="12" y="38" font-size="9.2" fill="#334155">{esc(truncate(n["dates"], 34))}</text>')
        if n["place"]:
            parts.append(f'  <text x="12" y="53" font-size="8.7" fill="#64748b">{esc(truncate(n["place"], 35))}</text>')
        parts.append("</g>")

    parts.append("</svg>")
    return "\n".join(parts), int(total_w), int(total_h), max_gen


def build_html(svg_text: str, nodes: dict, max_gen: int, title: str, ged_name: str) -> str:
    esc = html.escape
    total = len(nodes)
    paterna = sum(1 for n in nodes.values() if n["side"] == "paterna")
    materna = sum(1 for n in nodes.values() if n["side"] == "materna")
    today_str = date.today().strftime("%d/%m/%Y")

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<title>{esc(title)}</title>
<style>
  @page {{ size: A3 landscape; margin: 8mm; }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: "DejaVu Sans", Arial, sans-serif; background: #f1f5f9; color: #0f172a; }}
  header {{ background: #0f172a; color: #f8fafc; padding: 14px 20px; }}
  header h1 {{ margin: 0; font-size: 16px; }}
  header .sub {{ font-size: 11.5px; color: #cbd5e1; margin-top: 4px; }}
  .toolbar {{
    display: flex; flex-wrap: wrap; align-items: center; gap: 8px;
    padding: 10px 18px; background: #ffffff; border-bottom: 1px solid #cbd5e1;
    position: sticky; top: 0; z-index: 10;
  }}
  .toolbar button {{
    border: 1px solid #cbd5e1; background: #f8fafc; color: #0f172a;
    border-radius: 6px; padding: 5px 10px; font-size: 12px; cursor: pointer;
  }}
  .toolbar button:hover {{ background: #e2e8f0; }}
  .toolbar input[type="search"] {{
    border: 1px solid #cbd5e1; border-radius: 6px; padding: 5px 10px;
    font-size: 12px; min-width: 240px;
  }}
  .zoom-val {{ font-size: 12px; font-weight: bold; min-width: 44px; text-align: center; }}
  .legend {{ margin-left: auto; display: flex; flex-wrap: wrap; gap: 12px; font-size: 11px; color: #475569; }}
  .dot {{ display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: 4px; vertical-align: middle; }}
  #viewport {{ width: 100%; height: calc(100vh - 110px); overflow: auto; cursor: grab; background: #f8fafc; }}
  #viewport:active {{ cursor: grabbing; }}
  .node-card.match rect:first-of-type {{ stroke: #dc2626 !important; stroke-width: 2.8 !important; fill: #fef2f2 !important; }}
  .node-card.dim {{ opacity: 0.25; }}
  @media print {{
    header, .toolbar {{ display: none !important; }}
    #viewport {{ height: auto !important; overflow: visible !important; }}
    #viewport svg {{ width: 100% !important; height: auto !important; }}
  }}
</style>
</head>
<body>
  <header>
    <h1>{esc(title)} (Gen 0 → Gen {max_gen})</h1>
    <div class="sub">{total} ancestros directos ({paterna} rama paterna · {materna} rama materna) · Generado desde <code>{esc(ged_name)}</code> el {today_str}</div>
  </header>
  <div class="toolbar">
    <button type="button" id="btn-out">−</button>
    <span class="zoom-val" id="zoom-val">100%</span>
    <button type="button" id="btn-in">+</button>
    <button type="button" id="btn-reset">100%</button>
    <button type="button" id="btn-fit">Ajustar todo</button>
    <input type="search" id="search-box" placeholder="Buscar ancestro por nombre, lugar o año…">
    <span id="search-count" style="color:#475569;font-size:11.5px;"></span>
    <div class="legend">
      <span><i class="dot" style="background:#2563eb"></i>Rama paterna</span>
      <span><i class="dot" style="background:#0d9488"></i>Rama materna</span>
      <span><i class="dot" style="background:#c2410c"></i>Hipótesis</span>
      <span><i class="dot" style="background:#64748b"></i>Sin datos / Inclusa</span>
    </div>
  </div>
  <div id="viewport">{svg_text}</div>
  <script>
  (() => {{
    const vp = document.getElementById('viewport');
    const svg = vp.querySelector('svg');
    const vb = (svg.getAttribute('viewBox') || '').trim().split(/\\s+/).map(Number);
    const natW = vb[2] || 1800, natH = vb[3] || 1200;
    svg.removeAttribute('width'); svg.removeAttribute('height');
    let zoom = 1.0;
    const zLbl = document.getElementById('zoom-val');
    const applyZoom = (z) => {{
      zoom = Math.max(0.2, Math.min(3.5, z));
      svg.style.width = Math.round(natW * zoom) + 'px';
      svg.style.height = Math.round(natH * zoom) + 'px';
      zLbl.textContent = Math.round(zoom * 100) + '%';
    }};
    applyZoom(1.0);
    document.getElementById('btn-in').onclick = () => applyZoom(zoom * 1.25);
    document.getElementById('btn-out').onclick = () => applyZoom(zoom / 1.25);
    document.getElementById('btn-reset').onclick = () => applyZoom(1.0);
    document.getElementById('btn-fit').onclick = () => applyZoom(Math.min((vp.clientWidth - 20) / natW, (vp.clientHeight - 20) / natH));
    vp.addEventListener('wheel', (e) => {{
      if (!e.ctrlKey && !e.metaKey) return;
      e.preventDefault();
      applyZoom(zoom * (e.deltaY < 0 ? 1.15 : 1 / 1.15));
    }}, {{ passive: false }});
    let dragging = false, sx = 0, sy = 0, sl = 0, st = 0;
    vp.addEventListener('mousedown', (e) => {{ dragging = true; sx = e.clientX; sy = e.clientY; sl = vp.scrollLeft; st = vp.scrollTop; }});
    window.addEventListener('mousemove', (e) => {{ if (!dragging) return; vp.scrollLeft = sl - (e.clientX - sx); vp.scrollTop = st - (e.clientY - sy); }});
    window.addEventListener('mouseup', () => {{ dragging = false; }});

    const norm = s => s.normalize('NFD').replace(/[\\u0300-\\u036f]/g, '').toLowerCase();
    const cards = Array.from(svg.querySelectorAll('.node-card'));
    const sBox = document.getElementById('search-box');
    const sCnt = document.getElementById('search-count');
    sBox.addEventListener('input', () => {{
      const q = norm(sBox.value.trim());
      let first = null, hits = 0;
      cards.forEach(c => {{
        c.classList.remove('match', 'dim');
        if (!q) return;
        if (norm(c.dataset.search || '').includes(q)) {{
          c.classList.add('match');
          if (!first) first = c;
          hits++;
        }} else {{
          c.classList.add('dim');
        }}
      }});
      sCnt.textContent = q ? (hits ? `${{hits}} coincidencia(s)` : 'Sin resultados') : '';
      if (first) {{
        const m = (first.getAttribute('transform') || '').match(/translate\\(([^,]+),([^)]+)\\)/);
        if (m) vp.scrollTo({{ left: Math.max(0, parseFloat(m[1]) * zoom - vp.clientWidth / 2 + 120 * zoom), top: Math.max(0, parseFloat(m[2]) * zoom - vp.clientHeight / 2 + 32 * zoom), behavior: 'smooth' }});
      }}
    }});
  }})();
  </script>
</body>
</html>
"""


def render_pdf(html_path: Path, svg_path: Path, pdf_path: Path) -> bool:
    for browser in ("chromium", "chromium-browser", "google-chrome", "brave-browser", "brave"):
        exe = shutil.which(browser)
        if exe:
            subprocess.run(
                [exe, "--headless", "--disable-gpu", "--no-sandbox", "--no-pdf-header-footer", f"--print-to-pdf={pdf_path}", html_path.as_uri()],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            return True
    if shutil.which("rsvg-convert"):
        subprocess.run(["rsvg-convert", "--format=pdf", str(svg_path), "-o", str(pdf_path)], check=True)
        return True
    return False


def main():
    parser = argparse.ArgumentParser(description="Genera el árbol genealógico directo (SVG, HTML y PDF) desde GEDCOM.")
    parser.add_argument("--ged", type=Path, default=DEFAULT_GED, help="Archivo GEDCOM de entrada")
    parser.add_argument("--root", default="@I0001@", help="ID GEDCOM del titular (por defecto @I0001@)")
    parser.add_argument("--max-gen", type=int, default=None, help="Generación máxima (ej. 5 para árbol compacto de 6 generaciones; omitir para todas)")
    parser.add_argument("--out-prefix", type=Path, default=DEFAULT_PREFIX, help="Prefijo de salida (genera .svg, .html y .pdf)")
    parser.add_argument("--title", default="", help="Título personalizado del árbol")
    parser.add_argument("--no-pdf", action="store_true", help="Omitir generación de PDF")
    args = parser.parse_args()

    if not args.ged.exists():
        print(f"Error: no existe {args.ged}. Ejecuta primero scripts/exportar_gedcom.py.", file=sys.stderr)
        sys.exit(1)

    indis, fams = parse_gedcom(args.ged)
    nodes = extract_direct_tree(indis, fams, args.root, max_gen=args.max_gen)
    root_name = nodes[1]["name"]
    title = args.title or f"Árbol Genealógico Directo — {root_name}"

    svg_path = args.out_prefix.with_suffix(".svg")
    html_path = args.out_prefix.with_suffix(".html")
    pdf_path = args.out_prefix.with_suffix(".pdf")
    svg_path.parent.mkdir(parents=True, exist_ok=True)

    svg_text, w, h, max_gen = build_svg(nodes)
    svg_path.write_text(svg_text, encoding="utf-8")
    html_path.write_text(build_html(svg_text, nodes, max_gen, title, args.ged.name), encoding="utf-8")

    pdf_ok = False
    if not args.no_pdf:
        pdf_ok = render_pdf(html_path, svg_path, pdf_path)

    print(
        f"Generados: {svg_path}, {html_path}"
        + (f", {pdf_path}" if pdf_ok else " (PDF omitido)")
        + f" ({len(nodes)} ancestros directos, Gen 0..{max_gen}, {w}x{h}px)."
    )


if __name__ == "__main__":
    main()
