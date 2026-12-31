#!/usr/bin/env python3
"""
Exporta el árbol genealógico definido en JSON (fuente única de verdad) a GEDCOM 5.5.1 UTF-8,
aplicando validaciones estructurales y sanitizado de privacidad para publicación externa.

Uso:
  python3 scripts/exportar_gedcom.py
  python3 scripts/exportar_gedcom.py --input datos/arbol.example.json --output salida/arbol.ged
  python3 scripts/exportar_gedcom.py --public   # Anonimiza personas vivas (< 100 años sin defunción)
"""

import argparse
from collections import defaultdict, deque
from datetime import date
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INPUT = ROOT / "datos" / "arbol.json"
EXAMPLE_INPUT = ROOT / "datos" / "arbol.example.json"
DEFAULT_OUTPUT = ROOT / "salida" / "arbol.ged"

MONTHS = {
    1: "JAN", 2: "FEB", 3: "MAR", 4: "APR", 5: "MAY", 6: "JUN",
    7: "JUL", 8: "AUG", 9: "SEP", 10: "OCT", 11: "NOV", 12: "DEC",
}

LOCAL_FILE_RE = re.compile(
    r"(?:(?:evidencias|registro-civil|parroquial|ahds|hemeroteca-[a-z]+|familysearch|archivo-municipal|solicitudes-rc)/[^\s;,)\]]+"
    r"|(?<![A-Za-z0-9/])[.\w-]+\.(?:md|pdf|png|jpg|jpeg|json|py|svg|html|txt)(?:#L\d+(?:-L?\d+)?)?)",
    re.IGNORECASE,
)

DNI_RE = re.compile(r"\b\d{8}[A-Z]\b|\b[XYZ]\d{7}[A-Z]\b")
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")


def fmt_ged_date(raw: str) -> str:
    """Convierte DD/MM/YYYY, MM/YYYY o YYYY (con prefijos ABT/BEF/AFT/EST/CAL) a formato GEDCOM."""
    s = (raw or "").strip()
    if not s:
        return ""
    prefix = ""
    for kw in ("ABT ", "BEF ", "AFT ", "EST ", "CAL "):
        if s.upper().startswith(kw):
            prefix = kw
            s = s[len(kw):].strip()
            break
    if re.fullmatch(r"\d{2}/\d{2}/\d{4}", s):
        dd, mm, yyyy = map(int, s.split("/"))
        return f"{prefix}{dd} {MONTHS[mm]} {yyyy}"
    if re.fullmatch(r"\d{2}/\d{4}", s):
        mm, yyyy = map(int, s.split("/"))
        return f"{prefix}{MONTHS[mm]} {yyyy}"
    if re.fullmatch(r"\d{4}", s):
        return f"{prefix}{s}"
    return f"{prefix}{s}"


def extract_year(date_str: str) -> float | None:
    if not date_str:
        return None
    m = re.search(r"\b(\d{4})\b", date_str)
    if not m:
        return None
    yr = float(int(m.group(1)))
    up = date_str.upper()
    if up.startswith("BEF "):
        yr -= 0.5
    elif up.startswith("AFT "):
        yr += 0.5
    return yr


def ged_line(level: int, tag: str, value: str = "") -> list[str]:
    """Formatea una línea GEDCOM respetando el límite de longitud con CONT/CONC."""
    lines = []
    paragraphs = value.split("\n") if value else [""]
    for idx, para in enumerate(paragraphs):
        cur_tag = tag if idx == 0 else "CONT"
        cur_lvl = level if idx == 0 else level + 1
        prefix = f"{cur_lvl} {cur_tag}"
        if not para:
            lines.append(prefix)
            continue
        max_chunk = 200
        first = True
        pos = 0
        while pos < len(para):
            chunk = para[pos:pos + max_chunk]
            if pos + max_chunk < len(para) and " " in chunk:
                last_sp = chunk.rfind(" ")
                if last_sp > 80:
                    chunk = chunk[:last_sp + 1]
            if first:
                lines.append(f"{prefix} {chunk}")
                first = False
            else:
                lines.append(f"{level + 1} CONC {chunk}")
            pos += len(chunk)
    return lines


def sanitize_public_sources(sources: list[str]) -> list[str]:
    """Conserva únicamente enlaces públicos (http/https), eliminando rutas o archivos locales."""
    out = []
    seen = set()
    for s in sources or []:
        item = str(s).strip()
        if not item.startswith(("http://", "https://")):
            continue
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


def sanitize_public_note(note: str) -> str:
    """Elimina rutas locales del repositorio, DNI, emails y referencias privadas."""
    s = str(note or "").strip()
    if not s:
        return ""
    s = LOCAL_FILE_RE.sub("", s)
    s = DNI_RE.sub("[DNI omitido]", s)
    s = EMAIL_RE.sub("[email omitido]", s)
    replacements = [
        (r"\baportad[oa]s? por el usuario\b", "según dato familiar"),
        (r"\bcomunicad[oa]s? por el usuario\b", "según dato familiar"),
        (r"\bpor el usuario\b", "por la familia"),
        (r"\ben la captura local\b", "en el acta original"),
        (r"\ben la copia local\b", "en el acta original"),
        (r"\s*\(\s*[,;:.]*\s*\)", ""),
    ]
    for pat, repl in replacements:
        s = re.sub(pat, repl, s, flags=re.IGNORECASE)
    s = re.sub(r"\s+([,.;:])", r"\1", s)
    s = re.sub(r"[;:]\s*(?=[.;:]|$)", "", s)
    s = re.sub(r"\s{2,}", " ", s).strip()
    return s


def split_ged_name(full_name: str) -> str:
    """Convierte 'Nombre Apellido1 Apellido2' en 'Nombre /Apellido1 Apellido2/'."""
    clean = re.sub(r"\s*\([^)]*\)", "", (full_name or "")).strip()
    if not clean:
        return "Desconocido //"
    parts = clean.split()
    if len(parts) == 1:
        return f"{parts[0]} //"
    if len(parts) == 2:
        return f"{parts[0]} /{parts[1]}/"
    compound_given = {
        "josé maría", "josé manuel", "josé antonio", "josé luis", "josé benito",
        "juan manuel", "juan josé", "juan carlos", "juan antonio",
        "maría luisa", "maría josé", "maría isabel", "maría teresa", "maría antonia",
        "maría jesús", "maría dolores", "maría carmen", "ana maría", "luis miguel",
    }
    if len(parts) >= 4 and " ".join(parts[:2]).lower() in compound_given:
        return f"{' '.join(parts[:2])} /{' '.join(parts[2:])}/"
    if len(parts) >= 4 and parts[0].lower() == "maría" and parts[1].lower() in {"del", "de"}:
        if len(parts) >= 5:
            return f"{' '.join(parts[:3])} /{' '.join(parts[3:])}/"
        return f"{' '.join(parts[:3])} /{parts[3]}/"
    return f"{parts[0]} /{' '.join(parts[1:])}/"


def is_living(person: dict, cutoff_years: int = 100) -> bool:
    if person.get("living") is True:
        return True
    if person.get("living") is False:
        return False
    if person.get("deat") and any(person["deat"]):
        return False
    birt = person.get("birt")
    if birt and birt[0]:
        yr = extract_year(birt[0])
        if yr is not None and yr > date.today().year - cutoff_years:
            return True
    return False


def validate_tree(people: dict, families: list, root_id: str, allow_disconnected: bool = False) -> list[str]:
    """Ejecuta las reglas de integridad estructural del árbol."""
    errors = []

    if root_id not in people:
        errors.append(f"El nodo raíz '{root_id}' no existe en 'people'.")

    for pid, p in people.items():
        if p.get("sex") not in ("M", "F"):
            errors.append(f"Individuo '{pid}' ({p.get('name')}) tiene sexo inválido o 'U': {p.get('sex')!r}.")

    adj = defaultdict(set)
    for idx, fam in enumerate(families, 1):
        husb = fam.get("husb")
        wife = fam.get("wife")
        chil = fam.get("chil") or []
        if not husb and not wife:
            errors.append(f"Familia #{idx} no tiene ni padre (husb) ni madre (wife).")
        members = [m for m in [husb, wife, *chil] if m]
        for m in members:
            if m not in people:
                errors.append(f"Familia #{idx} referencia un individuo inexistente: '{m}'.")
        for a in members:
            for b in members:
                if a != b:
                    adj[a].add(b)

    if root_id in people and not allow_disconnected:
        seen = {root_id}
        q = deque([root_id])
        while q:
            u = q.popleft()
            for v in adj[u]:
                if v not in seen:
                    seen.add(v)
                    q.append(v)
        orphans = sorted(set(people) - seen)
        if orphans:
            errors.append(
                f"El árbol tiene {len(orphans)} individuo(s) desconectado(s) de la componente principal: "
                + ", ".join(orphans[:10])
                + ("..." if len(orphans) > 10 else "")
            )

    return errors


def export_gedcom(data: dict, output_path: Path, public_mode: bool = False, allow_disconnected: bool = False) -> dict:
    meta = data.get("meta") or {}
    root_id = meta.get("root_id")
    cutoff_years = int(meta.get("living_cutoff_years", 100))

    raw_people = data.get("people") or []
    if isinstance(raw_people, dict):
        people = {k: {"id": k, **v} for k, v in raw_people.items()}
    else:
        people = {p["id"]: p for p in raw_people}

    if not root_id and people:
        root_id = next(iter(people))

    families_in = data.get("families") or []
    errors = validate_tree(people, families_in, root_id, allow_disconnected=allow_disconnected)
    if errors:
        raise ValueError("Validación GEDCOM fallida:\n- " + "\n- ".join(errors))

    ordered_pids = [root_id] + sorted(k for k in people if k != root_id)
    indi_ids = {pid: f"I{i:04d}" for i, pid in enumerate(ordered_pids, 1)}

    families = []
    for idx, f in enumerate(families_in, 1):
        families.append({
            "id": f"F{idx:04d}",
            "husb": f.get("husb") or None,
            "wife": f.get("wife") or None,
            "chil": list(f.get("chil") or []),
            "marr": f.get("marr") or None,
        })

    def fam_sort_key(fam: dict) -> tuple[float, str]:
        if fam.get("marr") and fam["marr"][0]:
            yr = extract_year(fam["marr"][0])
            if yr is not None:
                return (yr, fam["id"])
        child_years = []
        for ch in fam["chil"]:
            birt = people[ch].get("birt")
            if birt and birt[0]:
                yr = extract_year(birt[0])
                if yr is not None:
                    child_years.append(yr)
        if child_years:
            return (min(child_years), fam["id"])
        return (9999.0, fam["id"])

    fam_by_id = {f["id"]: f for f in families}
    fams_of = defaultdict(list)
    famc_of = defaultdict(list)
    for fam in families:
        if fam["husb"]:
            fams_of[fam["husb"]].append(fam["id"])
        if fam["wife"]:
            fams_of[fam["wife"]].append(fam["id"])
        for ch in fam["chil"]:
            famc_of[ch].append(fam["id"])
    for pid in fams_of:
        fams_of[pid].sort(key=lambda fid: fam_sort_key(fam_by_id[fid]))

    today_ged = f"{date.today().day} {MONTHS[date.today().month]} {date.today().year}"
    submitter = meta.get("submitter") or "Genealogia Kit"

    out = [
        "0 HEAD",
        "1 SOUR genealogia-kit",
        "2 NAME Genealogia Kit Exporter",
        "2 VERS 1.0",
        "1 DEST GENEANET",
        f"1 DATE {today_ged}",
        "1 SUBM @SUBM1@",
        f"1 FILE {output_path.name}",
        "1 GEDC",
        "2 VERS 5.5.1",
        "2 FORM LINEAGE-LINKED",
        "1 CHAR UTF-8",
        "0 @SUBM1@ SUBM",
        f"1 NAME {submitter}",
    ]

    redacted_count = 0
    for pid in ordered_pids:
        p = people[pid]
        iid = indi_ids[pid]
        living = is_living(p, cutoff_years)
        redact = public_mode and living
        if redact:
            redacted_count += 1

        out.append(f"0 @{iid}@ INDI")
        if redact:
            out.extend(ged_line(1, "NAME", "Persona viva //"))
        else:
            gname = p.get("ged_name") or split_ged_name(p.get("name", ""))
            out.extend(ged_line(1, "NAME", gname))
        out.append(f"1 SEX {p['sex']}")

        if not redact:
            birt = p.get("birt")
            if birt and (birt[0] or (len(birt) > 1 and birt[1])):
                out.append("1 BIRT")
                if birt[0]:
                    out.append(f"2 DATE {fmt_ged_date(birt[0])}")
                if len(birt) > 1 and birt[1]:
                    out.extend(ged_line(2, "PLAC", birt[1]))
            deat = p.get("deat")
            if deat and (deat[0] or (len(deat) > 1 and deat[1])):
                out.append("1 DEAT")
                if deat[0]:
                    out.append(f"2 DATE {fmt_ged_date(deat[0])}")
                if len(deat) > 1 and deat[1]:
                    out.extend(ged_line(2, "PLAC", deat[1]))
            if p.get("occu"):
                out.extend(ged_line(1, "OCCU", p["occu"]))

        for fid in fams_of[pid]:
            out.append(f"1 FAMS @{fid}@")
        for fid in famc_of[pid]:
            out.append(f"1 FAMC @{fid}@")

        if not redact:
            note_parts = []
            for n in p.get("notes") or []:
                cleaned = sanitize_public_note(n)
                if cleaned and cleaned not in note_parts:
                    note_parts.append(cleaned)
            pub_sources = sanitize_public_sources(p.get("sources") or [])
            if pub_sources:
                note_parts.append("Fuentes: " + "; ".join(pub_sources))
            if note_parts:
                out.extend(ged_line(1, "NOTE", "\n".join(note_parts)))

    for fam in families:
        out.append(f"0 @{fam['id']}@ FAM")
        if fam["husb"]:
            out.append(f"1 HUSB @{indi_ids[fam['husb']]}@")
        if fam["wife"]:
            out.append(f"1 WIFE @{indi_ids[fam['wife']]}@")
        for ch in fam["chil"]:
            out.append(f"1 CHIL @{indi_ids[ch]}@")
        marr = fam.get("marr")
        if marr and (marr[0] or (len(marr) > 1 and marr[1])):
            both_living_redacted = public_mode and (
                (fam["husb"] and is_living(people[fam["husb"]], cutoff_years))
                or (fam["wife"] and is_living(people[fam["wife"]], cutoff_years))
            )
            if not both_living_redacted:
                out.append("1 MARR")
                if marr[0]:
                    out.append(f"2 DATE {fmt_ged_date(marr[0])}")
                if len(marr) > 1 and marr[1]:
                    out.extend(ged_line(2, "PLAC", marr[1]))

    out.append("0 TRLR")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(out) + "\n", encoding="utf-8")

    return {
        "output": str(output_path),
        "individuals": len(ordered_pids),
        "families": len(families),
        "lines": len(out),
        "redacted_living": redacted_count,
    }


def main():
    parser = argparse.ArgumentParser(description="Exporta datos/arbol.json a GEDCOM 5.5.1 UTF-8.")
    parser.add_argument("--input", "-i", type=Path, default=None, help="Ruta al archivo JSON del árbol (por defecto datos/arbol.json)")
    parser.add_argument("--output", "-o", type=Path, default=DEFAULT_OUTPUT, help="Ruta de salida .ged (por defecto salida/arbol.ged)")
    parser.add_argument("--demo", action="store_true", help="Usar datos/arbol.example.json como entrada")
    parser.add_argument("--public", action="store_true", help="Modo publicación externa: anonimiza personas vivas")
    parser.add_argument("--allow-disconnected", action="store_true", help="Permitir nodos desconectados de la componente principal")
    args = parser.parse_args()

    in_path = EXAMPLE_INPUT if args.demo else (args.input or DEFAULT_INPUT)
    if not in_path.exists():
        print(f"Error: no existe {in_path}. Copia datos/arbol.example.json a datos/arbol.json o usa --demo.", file=sys.stderr)
        sys.exit(1)

    data = json.loads(in_path.read_text(encoding="utf-8"))
    res = export_gedcom(data, args.output, public_mode=args.public, allow_disconnected=args.allow_disconnected)
    print(
        f"Generado {res['output']}: {res['individuals']} personas (INDI), "
        f"{res['families']} familias (FAM), {res['lines']} líneas"
        + (f" ({res['redacted_living']} vivas anonimizadas)" if args.public else "")
        + "."
    )


if __name__ == "__main__":
    main()
