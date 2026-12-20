#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from pathlib import Path
import shutil
import re
import subprocess

FINAL = Path("FINAL_DELIVERABLES")
ARCHIVE = Path("ARCHIVE_OBSOLETE_READABLES")
REPORT = FINAL / "REPORT_MATERIALS"
SCRIPTS = Path("scripts")

# 1. Move obsolete old filtered files out of FINAL_DELIVERABLES.
# These are old intermediate files like *_FILTERED.md, not *_FILTERED_V2.md and not *_FINAL_TEACHER.md.
moved = 0
for f in sorted(FINAL.rglob("*_FILTERED.md")):
    if "FILTERED_V2" in f.name or "FINAL_TEACHER" in f.name:
        continue

    rel = f.relative_to(FINAL)
    dest = ARCHIVE / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(f), str(dest))
    print(f"Moved obsolete file: {f} -> {dest}")
    moved += 1

# 2. Clean broken French contractions in all final deliverable text files.
# Examples:
# C 〔pause longue〕 'est -> C'est
# c 〔hésitation possible〕 'est -> c'est
# J 〔pause longue〕 'ai -> J'ai
# Qu 〔pause longue〕 'est -> Qu'est
ANN = r"(?:\s*(?:〔[^〕]+〕|\[[^\]]+\])\s*)+"

CONTRACTION_RE = re.compile(
    rf"\b([Qq]u|[CcJjLlDdSsNnMmTt]){ANN}(['’]\s*[A-Za-zÀ-ÖØ-öø-ÿ]+)"
)

SPACE_APOS_RE = re.compile(
    r"\b([Qq]u|[CcJjLlDdSsNnMmTt])\s+(['’])\s*([A-Za-zÀ-ÖØ-öø-ÿ]+)"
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

    text, n1 = CONTRACTION_RE.subn(repl, text)
    text, n2 = SPACE_APOS_RE.subn(lambda m: m.group(1) + m.group(2) + m.group(3), text)

    if text != old:
        path.write_text(text, encoding="utf-8")
        changed_files += 1
        total_fixes += n1 + n2
        print(f"Cleaned contractions: {path} | fixes={n1+n2}")

# 3. Update documentation note.
note = """

## Nettoyage final des anciennes versions intermédiaires

Les anciennes versions intermédiaires `*_FILTERED.md` ont été retirées du dossier `FINAL_DELIVERABLES` afin d’éviter toute confusion avec les versions finales. Les fichiers recommandés pour la consultation sont les versions `*_FINAL_TEACHER.md`. Les versions techniques complètes restent disponibles séparément pour la traçabilité.
"""

for doc in [
    FINAL / "README_FINAL_EXPERIMENTS.md",
    FINAL / "FINAL_COVERAGE_SUMMARY.md",
    REPORT / "09_historique_detaille_pipeline_fr.md",
]:
    if doc.exists():
        t = doc.read_text(encoding="utf-8", errors="replace")
        if "Nettoyage final des anciennes versions intermédiaires" not in t:
            doc.write_text(t.rstrip() + note + "\n", encoding="utf-8")

# 4. Update indexes.
(FINAL / "FINAL_FILE_INDEX.txt").write_text(
    "\n".join(sorted(str(p) for p in FINAL.rglob("*") if p.is_file())) + "\n",
    encoding="utf-8"
)

REPORT.mkdir(parents=True, exist_ok=True)
(REPORT / "SCRIPTS_FILE_INDEX.txt").write_text(
    "\n".join(sorted(str(p) for p in SCRIPTS.glob("*") if p.is_file())) + "\n",
    encoding="utf-8"
)

# 5. Rebuild zip.
zip_path = Path("FINAL_DELIVERABLES_COMPLETE.zip")
if zip_path.exists():
    zip_path.unlink()

subprocess.run(["zip", "-r", str(zip_path), str(FINAL)], check=True, stdout=subprocess.DEVNULL)

# 6. Final checks.
bad_pattern = re.compile(
    rf"\b([Qq]u|[CcJjLlDdSsNnMmTt]){ANN}['’]"
)

hits = []
for path in sorted(FINAL.rglob("*")):
    if not path.is_file() or path.suffix not in {".md", ".txt", ".csv"}:
        continue
    text = path.read_text(encoding="utf-8", errors="replace")
    if bad_pattern.search(text):
        hits.append(str(path))

old_filtered_left = [
    str(p) for p in FINAL.rglob("*_FILTERED.md")
    if "FILTERED_V2" not in p.name and "FINAL_TEACHER" not in p.name
]

print("")
print("Summary:")
print(f"Moved obsolete *_FILTERED.md files: {moved}")
print(f"Changed files for contraction cleanup: {changed_files}")
print(f"Total contraction fixes: {total_fixes}")
print(f"Old *_FILTERED.md remaining in FINAL_DELIVERABLES: {len(old_filtered_left)}")
print(f"Broken contraction pattern files remaining: {len(hits)}")
print(f"Final zip: {zip_path} ({zip_path.stat().st_size / (1024*1024):.1f} MB)")

if old_filtered_left:
    print("\nOld filtered files still remaining:")
    for x in old_filtered_left[:50]:
        print("-", x)

if hits:
    print("\nFiles still containing broken contraction patterns:")
    for x in hits[:50]:
        print("-", x)
