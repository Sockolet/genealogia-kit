#!/usr/bin/env python3
"""
Genera un informe y árbol genealógico extenso (HTML interactivo + PDF)
leyendo todas las personas, familias, fechas, lugares, fuentes y notas
de un archivo GEDCOM 5.5.1 (`salida/arbol.ged`).

Salidas:
  - <out-prefix>.html (diagramas Graphviz por rama con zoom/pan + fichas completas)
  - <out-prefix>.pdf  (si chromium está instalado)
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
import tempfile

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_GED = ROOT / "salida" / "arbol.ged"
DEFAULT_PREFIX = ROOT / "salida" / "arbol-extenso"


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
                    "occu": "", "fams": [], "famc": [],
                    "notes": [], "sources": [],
                }
            elif xref and tag == "FAM":
                cur_type, cur_id = "FAM", xref
                fams[xref] = {"id": xref, "husb": "", "wife": "", "chil": [], "marr": {"date": "", "plac": ""}}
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
                elif tag == "FAMS":
                    p["fams"].append(val)
                elif tag == "FAMC":
                    p["famc"].append(val)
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


def compute_generations(indis, fams, root_id="@I0001@"):
    gens = {root_id: 0}
    q = deque([root_id])
    while q:
        pid = q.popleft()
        g = gens[pid]
        p = indis.get(pid)
        if not p:
            continue
        for fid in p["famc"]:
            fam = fams.get(fid)
            if not fam:
                continue
            for par in (fam["husb"], fam["wife"]):
                if par and par not in gens:
                    gens[par] = g + 1
                    q.append(par)
            for sib in fam["chil"]:
                if sib and sib not in gens:
                    gens[sib] = g
                    q.append(sib)
        for fid in p["fams"]:
            fam = fams.get(fid)
            if not fam:
                continue
            for sp in (fam["husb"], fam["wife"]):
                if sp and sp not in gens:
                    gens[sp] = g
                    q.append(sp)
            for ch in fam["chil"]:
                if ch and ch not in gens:
                    gens[ch] = g - 1
                    q.append(ch)
    for pid in indis:
        gens.setdefault(pid, 99)
    return gens


def classify_branches(indis, fams, root_id="@I0001@"):
    branch = {root_id: "Raíz"}
    root_p = indis[root_id]
    root_parent_fams = set(root_p["famc"])
    paternal_seeds, maternal_seeds = [], []
    for fid in root_parent_fams:
        fam = fams.get(fid)
        if fam:
            if fam["husb"]:
                paternal_seeds.append(fam["husb"])
                branch[fam["husb"]] = "Paterna"
            if fam["wife"]:
                maternal_seeds.append(fam["wife"])
                branch[fam["wife"]] = "Materna"

    def bfs_side(seeds, label):
        q = deque(seeds)
        while q:
            pid = q.popleft()
            p = indis.get(pid)
            if not p:
                continue
            for fid in (*p["famc"], *p["fams"]):
                if fid in root_parent_fams:
                    continue
                fam = fams.get(fid)
                if not fam:
                    continue
                for x in [fam["husb"], fam["wife"], *fam["chil"]]:
                    if x and x not in branch and x != root_id:
                        branch[x] = label
                        q.append(x)

    bfs_side(paternal_seeds, "Paterna")
    bfs_side(maternal_seeds, "Materna")
    for pid in indis:
        branch.setdefault(pid, "Otra / Colateral")
    return branch


def short_label(p):
    name = p["name"] or p["id"]
    b, d = p["birt"]["date"], p["deat"]["date"]
    years = f"\\n{b or '?'} – {d or ''}".rstrip(" –") if (b or d) else ""
    return f"{name}{years}".replace('"', '\\"')


def node_style(p):
    notes_low = " ".join(p["notes"]).lower()
    if "[hipótesis" in notes_low or "hipótesis" in notes_low:
        return "#fff7ed", "#c2410c"
    if "[documentado en prensa" in notes_low:
        return "#f0fdfa", "#0e7490"
    if p["sources"] or "[documentado" in notes_low:
        return "#ecfdf5", "#047857"
    return "#f8fafc", "#64748b"


def render_dot_svg(indis, fams, branch_map, target_branch, root_id="@I0001@"):
    if not shutil.which("dot"):
        return '<p style="padding:16px;color:#b45309;">Instala <code>graphviz</code> (comando <code>dot</code>) para renderizar los diagramas vectoriales de ramas.</p>'

    included = {pid for pid, br in branch_map.items() if br == target_branch or pid == root_id}
    lines = [
        "digraph G {",
        "  rankdir=BT;",
        "  splines=ortho;",
        "  nodesep=0.22;",
        "  ranksep=0.45;",
        '  node [shape=box, style="rounded,filled", fontname="DejaVu Sans", fontsize=9, margin="0.08,0.05"];',
        '  edge [color="#64748b", arrowsize=0.6];',
    ]

    for pid in sorted(included, key=lambda x: int(re.sub(r"\D", "", x) or 0)):
        p = indis[pid]
        fill, border = node_style(p)
        penwidth = "2.2" if pid == root_id else "1.1"
        lines.append(f'  "{pid}" [label="{short_label(p)}", fillcolor="{fill}", color="{border}", penwidth={penwidth}];')

    for fid, fam in fams.items():
        parents_in = [x for x in (fam["husb"], fam["wife"]) if x and x in included]
        chils = [c for c in fam["chil"] if c in included]
        if not parents_in:
            continue
        fnode = f"F_{fid.strip('@')}"
        mdate = fam["marr"]["date"]
        flabel = f"× {mdate}" if mdate else ""
        lines.append(f'  "{fnode}" [shape=point, width=0.07, height=0.07, label="{flabel}", color="#475569"];')
        for c in chils:
            lines.append(f'  "{c}" -> "{fnode}" [dir=none];')
        for par in parents_in:
            lines.append(f'  "{fnode}" -> "{par}";')

    lines.append("}")
    with tempfile.NamedTemporaryFile("w", suffix=".dot", delete=False, encoding="utf-8") as tf:
        tf.write("\n".join(lines))
        dot_file = Path(tf.name)
    try:
        res = subprocess.run(["dot", "-Tsvg", str(dot_file)], check=True, capture_output=True, text=True)
        svg = re.sub(r"^<\?xml[^>]*\?>\s*", "", res.stdout)
        svg = re.sub(r"<!DOCTYPE[^>]*>\s*", "", svg)
        return svg
    finally:
        dot_file.unlink(missing_ok=True)


def build_html(indis, fams, gens, branch_map, svg_paternal, svg_maternal, title, ged_name):
    esc = html.escape
    today_str = date.today().strftime("%d/%m/%Y")

    total_indi = len(indis)
    total_fam = len(fams)
    doc_count = sum(1 for p in indis.values() if p["sources"] or "[documentado" in " ".join(p["notes"]).lower())
    hyp_count = sum(1 for p in indis.values() if "hipótesis" in " ".join(p["notes"]).lower())

    sections_html = []
    for br_name in ("Raíz", "Paterna", "Materna", "Otra / Colateral"):
        pids = [pid for pid, b in branch_map.items() if b == br_name]
        if not pids:
            continue
        pids.sort(key=lambda pid: (-gens.get(pid, 0), indis[pid]["name"]))
        cards = []
        for pid in pids:
            p = indis[pid]
            g = gens.get(pid, 0)
            notes_low = " ".join(p["notes"]).lower()
            badge_cls = "hyp" if "hipótesis" in notes_low else ("press" if "prensa" in notes_low else "doc")
            badge_txt = "Hipótesis" if badge_cls == "hyp" else ("Prensa" if badge_cls == "press" else "Documentado")

            parents = []
            for fid in p["famc"]:
                f = fams.get(fid)
                if f:
                    for par in (f["husb"], f["wife"]):
                        if par and par in indis:
                            parents.append(indis[par]["name"])
            spouses = []
            children = []
            for fid in p["fams"]:
                f = fams.get(fid)
                if f:
                    for sp in (f["husb"], f["wife"]):
                        if sp and sp != pid and sp in indis:
                            m_txt = f" (× {f['marr']['date']})" if f["marr"]["date"] else ""
                            spouses.append(indis[sp]["name"] + m_txt)
                    for ch in f["chil"]:
                        if ch in indis:
                            children.append(indis[ch]["name"])

            birt_txt = " · ".join(x for x in (p["birt"]["date"], p["birt"]["plac"]) if x) or "—"
            deat_txt = " · ".join(x for x in (p["deat"]["date"], p["deat"]["plac"]) if x) or "—"
            notes_li = "".join(f"<li>{esc(n)}</li>" for n in p["notes"])
            notes_block = f'<ul class="notes">{notes_li}</ul>' if notes_li else ""

            cards.append(f"""
            <article class="card">
              <div class="card-head">
                <span class="gen-tag">Gen {g:+d}</span>
                <h3>{esc(p['name'])}</h3>
                <span class="badge {badge_cls}">{badge_txt}</span>
              </div>
              <div class="meta-grid">
                <div><strong>Nacimiento:</strong> {esc(birt_txt)}</div>
                <div><strong>Defunción:</strong> {esc(deat_txt)}</div>
                <div><strong>Padres:</strong> {esc(', '.join(parents) or '—')}</div>
                <div><strong>Cónyuge(s):</strong> {esc('; '.join(spouses) or '—')}</div>
                <div><strong>Hijos:</strong> {esc(', '.join(children) or '—')}</div>
                <div><strong>Oficio:</strong> {esc(p['occu'] or '—')}</div>
              </div>
              {notes_block}
            </article>""")

        sections_html.append(f"""
        <section class="directory">
          <h2>Directorio — Rama {esc(br_name)} ({len(pids)} personas)</h2>
          <div class="cards-grid">{''.join(cards)}</div>
        </section>""")

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<title>{esc(title)}</title>
<style>
  @page {{ size: A4 landscape; margin: 10mm; }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: "DejaVu Sans", Arial, sans-serif; color: #0f172a; background: #f8fafc; }}
  .cover {{ background: #0f172a; color: #f8fafc; padding: 28px 32px; }}
  .cover h1 {{ margin: 0 0 8px 0; font-size: 22px; }}
  .cover p {{ margin: 0 0 18px 0; font-size: 12.5px; color: #cbd5e1; max-width: 900px; }}
  .stats {{ display: flex; flex-wrap: wrap; gap: 14px; }}
  .stat {{ background: rgba(255,255,255,0.08); border: 1px solid rgba(255,255,255,0.14); border-radius: 8px; padding: 10px 16px; min-width: 140px; }}
  .stat .num {{ font-size: 22px; font-weight: bold; }}
  .stat .lbl {{ font-size: 11px; color: #cbd5e1; }}
  section.diagram-page, section.directory {{ padding: 20px 26px; page-break-before: always; }}
  h2 {{ margin: 0 0 12px 0; font-size: 16px; color: #0f172a; border-bottom: 2px solid #cbd5e1; padding-bottom: 6px; }}
  .svg-toolbar {{ display: flex; align-items: center; gap: 8px; margin-bottom: 8px; font-size: 12px; }}
  .svg-toolbar button {{ border: 1px solid #cbd5e1; background: #fff; border-radius: 5px; padding: 4px 9px; cursor: pointer; }}
  .svg-toolbar .hint {{ color: #64748b; margin-left: 8px; font-size: 11px; }}
  .svg-box {{ width: 100%; height: 68vh; overflow: auto; background: #fff; border: 1px solid #cbd5e1; border-radius: 8px; cursor: grab; padding: 10px; }}
  .cards-grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(380px, 1fr)); gap: 12px; }}
  .card {{ background: #fff; border: 1px solid #cbd5e1; border-radius: 8px; padding: 10px 12px; break-inside: avoid; }}
  .card-head {{ display: flex; align-items: center; gap: 8px; margin-bottom: 6px; }}
  .card-head h3 {{ margin: 0; font-size: 12.5px; flex: 1; }}
  .gen-tag {{ font-size: 10px; font-weight: bold; color: #1d4ed8; background: #eff6ff; padding: 2px 6px; border-radius: 4px; }}
  .badge {{ font-size: 9.5px; font-weight: bold; padding: 2px 7px; border-radius: 99px; }}
  .badge.doc {{ background: #ecfdf5; color: #047857; border: 1px solid #a7f3d0; }}
  .badge.press {{ background: #f0fdfa; color: #0e7490; border: 1px solid #99f6e4; }}
  .badge.hyp {{ background: #fff7ed; color: #c2410c; border: 1px solid #fed7aa; }}
  .meta-grid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 3px 10px; font-size: 10.5px; color: #1e293b; }}
  ul.notes {{ margin: 6px 0 0 0; padding-left: 16px; font-size: 10px; color: #475569; }}
  @media print {{
    .svg-toolbar {{ display: none !important; }}
    .svg-box {{ height: auto !important; overflow: visible !important; border: none; }}
    .svg-box svg {{ max-width: 100% !important; height: auto !important; }}
  }}
</style>
</head>
<body>
  <section class="cover">
    <h1>{esc(title)}</h1>
    <p>Compilación integral generada automáticamente desde <code>{esc(ged_name)}</code> el {today_str}. Incluye diagramas vectoriales completos por rama (ancestros directos y colaterales) y directorio de fichas documentales.</p>
    <div class="stats">
      <div class="stat"><div class="num">{total_indi}</div><div class="lbl">Personas registradas</div></div>
      <div class="stat"><div class="num">{total_fam}</div><div class="lbl">Familias / Uniones</div></div>
      <div class="stat"><div class="num">{doc_count}</div><div class="lbl">Con fuente documental</div></div>
      <div class="stat"><div class="num">{hyp_count}</div><div class="lbl">Hipótesis abiertas</div></div>
    </div>
  </section>

  <section class="diagram-page">
    <h2>1. Diagrama completo — Rama Paterna</h2>
    <div class="svg-toolbar" data-target="svg-paternal">
      <button type="button" data-action="out">−</button>
      <span class="zoom-val">100%</span>
      <button type="button" data-action="in">+</button>
      <button type="button" data-action="reset">100%</button>
      <button type="button" data-action="fit">Ajustar</button>
      <span class="hint">Arrastra para mover · Ctrl + rueda para zoom</span>
    </div>
    <div class="svg-box" id="svg-paternal">{svg_paternal}</div>
  </section>

  <section class="diagram-page">
    <h2>2. Diagrama completo — Rama Materna</h2>
    <div class="svg-toolbar" data-target="svg-maternal">
      <button type="button" data-action="out">−</button>
      <span class="zoom-val">100%</span>
      <button type="button" data-action="in">+</button>
      <button type="button" data-action="reset">100%</button>
      <button type="button" data-action="fit">Ajustar</button>
      <span class="hint">Arrastra para mover · Ctrl + rueda para zoom</span>
    </div>
    <div class="svg-box" id="svg-maternal">{svg_maternal}</div>
  </section>

  {''.join(sections_html)}

  <script>
  (() => {{
    document.querySelectorAll('.svg-box').forEach((box) => {{
      const svg = box.querySelector('svg');
      if (!svg) return;
      const vb = (svg.getAttribute('viewBox') || '').trim().split(/\\s+/).map(Number);
      const natW = vb.length === 4 && vb[2] > 0 ? vb[2] : 1200;
      const natH = vb.length === 4 && vb[3] > 0 ? vb[3] : 800;
      svg.removeAttribute('width'); svg.removeAttribute('height');
      let zoom = 1.0;
      const toolbar = document.querySelector(`.svg-toolbar[data-target="${{box.id}}"]`);
      const zoomLabel = toolbar ? toolbar.querySelector('.zoom-val') : null;
      const applyZoom = (z) => {{
        zoom = Math.max(0.15, Math.min(4.0, z));
        svg.style.width = Math.round(natW * zoom) + 'px';
        svg.style.height = Math.round(natH * zoom) + 'px';
        if (zoomLabel) zoomLabel.textContent = Math.round(zoom * 100) + '%';
      }};
      applyZoom(1.0);
      if (toolbar) {{
        toolbar.addEventListener('click', (e) => {{
          const btn = e.target.closest('button');
          if (!btn) return;
          const act = btn.dataset.action;
          if (act === 'in') applyZoom(zoom * 1.25);
          else if (act === 'out') applyZoom(zoom / 1.25);
          else if (act === 'reset') applyZoom(1.0);
          else if (act === 'fit') applyZoom(Math.min((box.clientWidth - 24) / natW, (box.clientHeight - 24) / natH));
        }});
      }}
      box.addEventListener('wheel', (e) => {{
        if (!e.ctrlKey && !e.metaKey) return;
        e.preventDefault();
        applyZoom(zoom * (e.deltaY < 0 ? 1.15 : 1 / 1.15));
      }}, {{ passive: false }});
      let dragging = false, sx = 0, sy = 0, sl = 0, st = 0;
      box.addEventListener('mousedown', (e) => {{ dragging = true; sx = e.clientX; sy = e.clientY; sl = box.scrollLeft; st = box.scrollTop; }});
      window.addEventListener('mousemove', (e) => {{ if (!dragging) return; box.scrollLeft = sl - (e.clientX - sx); box.scrollTop = st - (e.clientY - sy); }});
      window.addEventListener('mouseup', () => {{ dragging = false; }});
    }});
  }})();
  </script>
</body>
</html>
"""


def render_pdf(html_path: Path, pdf_path: Path) -> bool:
    for browser in ("chromium", "chromium-browser", "google-chrome", "brave-browser", "brave"):
        exe = shutil.which(browser)
        if exe:
            subprocess.run(
                [exe, "--headless", "--disable-gpu", "--no-sandbox", "--no-pdf-header-footer", f"--print-to-pdf={pdf_path}", html_path.as_uri()],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            return True
    return False


def main():
    parser = argparse.ArgumentParser(description="Genera el árbol genealógico extenso (HTML + PDF) desde GEDCOM.")
    parser.add_argument("--ged", type=Path, default=DEFAULT_GED, help="Archivo GEDCOM de entrada")
    parser.add_argument("--root", default="@I0001@", help="ID GEDCOM del titular (por defecto @I0001@)")
    parser.add_argument("--out-prefix", type=Path, default=DEFAULT_PREFIX, help="Prefijo de salida (genera .html y .pdf)")
    parser.add_argument("--title", default="", help="Título personalizado del informe")
    parser.add_argument("--no-pdf", action="store_true", help="Omitir generación de PDF")
    args = parser.parse_args()

    if not args.ged.exists():
        print(f"Error: no existe {args.ged}. Ejecuta primero scripts/exportar_gedcom.py.", file=sys.stderr)
        sys.exit(1)

    indis, fams = parse_gedcom(args.ged)
    if args.root not in indis:
        print(f"Error: no se encontró {args.root} en {args.ged}.", file=sys.stderr)
        sys.exit(1)

    gens = compute_generations(indis, fams, args.root)
    branch_map = classify_branches(indis, fams, args.root)
    title = args.title or f"Árbol Genealógico Extenso — {indis[args.root]['name']}"

    svg_paternal = render_dot_svg(indis, fams, branch_map, "Paterna", args.root)
    svg_maternal = render_dot_svg(indis, fams, branch_map, "Materna", args.root)

    html_path = args.out_prefix.with_suffix(".html")
    pdf_path = args.out_prefix.with_suffix(".pdf")
    html_path.parent.mkdir(parents=True, exist_ok=True)
    html_path.write_text(build_html(indis, fams, gens, branch_map, svg_paternal, svg_maternal, title, args.ged.name), encoding="utf-8")

    pdf_ok = False
    if not args.no_pdf:
        pdf_ok = render_pdf(html_path, pdf_path)

    print(
        f"Generado {html_path}"
        + (f" y {pdf_path}" if pdf_ok else " (PDF omitido)")
        + f" ({len(indis)} personas, {len(fams)} familias)."
    )


if __name__ == "__main__":
    main()
