#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from pathlib import Path
import re
import subprocess

FINAL = Path("FINAL_DELIVERABLES")
REPORT = FINAL / "REPORT_MATERIALS"
NOTES = Path("notes")
SCRIPTS = Path("scripts")

# Annotation inserted between a French word and an apostrophe:
# Aujourd〔hésitation possible〕'hui -> Aujourd'hui
# qu〔pause longue〕'on -> qu'on
# n〔pause longue〕'a -> n'a
# quelqu〔pause longue〕'un -> quelqu'un
ANN = r"(?:\s*(?:〔[^〕]+〕|\[[^\]]+\])\s*)+"

GENERAL_APOS_RE = re.compile(
    rf"\b([A-Za-zÀ-ÖØ-öø-ÿ]+){ANN}(['’]\s*[A-Za-zÀ-ÖØ-öø-ÿ]+)"
)

SPACE_APOS_RE = re.compile(
    r"\b([A-Za-zÀ-ÖØ-öø-ÿ]+)\s+(['’])\s*([A-Za-zÀ-ÖØ-öø-ÿ]+)"
)

targets = []
for ext in ("*.md", "*.txt", "*.csv"):
    targets.extend(FINAL.rglob(ext))

changed_files = 0
total_fixes = 0

for path in sorted(set(targets)):
    text = path.read_text(encoding="utf-8", errors="replace")
    old = text

    def repl(m):
        return m.group(1) + m.group(2).replace(" ", "")

    text, n1 = GENERAL_APOS_RE.subn(repl, text)
    text, n2 = SPACE_APOS_RE.subn(lambda m: m.group(1) + m.group(2) + m.group(3), text)

    if text != old:
        path.write_text(text, encoding="utf-8")
        changed_files += 1
        total_fixes += n1 + n2
        print(f"Updated {path} | fixes={n1+n2}")

# Note
NOTES.mkdir(exist_ok=True)
(NOTES / "pipeline_v19_apostrophe_cleanup_fr.md").write_text("""# Pipeline v19 — nettoyage général des apostrophes coupées par les annotations

## Objectif

La version v19 complète le nettoyage v18. Elle corrige les cas où une annotation automatique apparaît au milieu d’un mot français avec apostrophe.

## Exemples corrigés

- `Aujourd〔hésitation possible〕'hui` devient `Aujourd'hui` ;
- `qu〔pause longue〕'on` devient `qu'on` ;
- `n〔pause longue〕'a` devient `n'a` ;
- `quelqu〔pause longue〕'un` devient `quelqu'un`.

## Rôle

Cette étape améliore la lisibilité des versions finales lisibles sans modifier les versions techniques complètes.
""", encoding="utf-8")

# Update docs
add = """

## Post-traitement v19 — nettoyage général des apostrophes

Un nettoyage v19 a été ajouté afin de corriger les cas où une annotation automatique apparaissait au milieu d’un mot avec apostrophe, par exemple `Aujourd'hui`, `qu'on`, `n'a` ou `quelqu'un`. Cette étape améliore uniquement la lisibilité des versions finales.
"""

for doc in [
    FINAL / "README_FINAL_EXPERIMENTS.md",
    FINAL / "FINAL_COVERAGE_SUMMARY.md",
    REPORT / "09_historique_detaille_pipeline_fr.md",
    REPORT / "10_quality_audit_final_teacher_outputs.md",
]:
    if doc.exists():
        t = doc.read_text(encoding="utf-8", errors="replace")
        if "Post-traitement v19" not in t:
            doc.write_text(t.rstrip() + add + "\n", encoding="utf-8")

# Update indexes
(FINAL / "FINAL_FILE_INDEX.txt").write_text(
    "\n".join(sorted(str(p) for p in FINAL.rglob("*") if p.is_file())) + "\n",
    encoding="utf-8"
)

REPORT.mkdir(exist_ok=True)
(REPORT / "SCRIPTS_FILE_INDEX.txt").write_text(
    "\n".join(sorted(str(p) for p in SCRIPTS.glob("*") if p.is_file())) + "\n",
    encoding="utf-8"
)

# Rebuild zip
zip_path = Path("FINAL_DELIVERABLES_COMPLETE.zip")
if zip_path.exists():
    zip_path.unlink()
subprocess.run(["zip", "-r", str(zip_path), str(FINAL)], stdout=subprocess.DEVNULL, check=True)

print("")
print(f"Changed files: {changed_files}")
print(f"Total apostrophe cleanup fixes: {total_fixes}")
print(f"Final zip: {zip_path} ({zip_path.stat().st_size / (1024*1024):.1f} MB)")
