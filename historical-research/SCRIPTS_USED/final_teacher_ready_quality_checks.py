#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Final teacher-ready quality checks and light cleanup for the ASR/diarization deliverables.

This script is intended to be run from the root of the final package or from the original
project root. It performs the last reproducible checks used for the submission package:
- detect old human-checking phrasing;
- detect annotations inserted inside French apostrophe forms;
- detect leftover intermediate transcript files;
- list FINAL_TEACHER and FINAL_HANDOFF_MASTER files;
- regenerate a small sanity-audit markdown report.

It does not rerun pyannote.audio or Whisper.
"""

from pathlib import Path
import re
from datetime import datetime

BASE = Path(".")
if (BASE / "FINAL_DELIVERABLES_READY_TO_SUBMIT").exists():
    BASE = BASE / "FINAL_DELIVERABLES_READY_TO_SUBMIT"
elif (BASE / "FINAL_DELIVERABLES").exists():
    BASE = BASE / "FINAL_DELIVERABLES"

REPORT = BASE / "REPORT_MATERIALS"
REPORT.mkdir(parents=True, exist_ok=True)

OLD_HUMAN = re.compile(
    r"À vérifier à l’écoute avant conservation|À vérifier à l'écoute avant conservation|"
    r"vérification humaine|Vérification humaine|vérification manuelle|Vérification manuelle|"
    r"human checking|Human checking"
)
BROKEN_APOS = re.compile(
    r"[A-Za-zÀ-ÖØ-öø-ÿ]+[ \t]*(?:〔[^〕]+〕|\[[^\]]+\])[ \t]*['’][A-Za-zÀ-ÖØ-öø-ÿ]+"
)

def is_intermediate_transcript(path: Path) -> bool:
    name = path.name
    if path.suffix.lower() != ".md":
        return False
    if "FINAL_TEACHER" in name or "FINAL_HANDOFF_MASTER" in name:
        return False
    markers = [
        "HUMAN_READABLE_FOR_CORRECTION",
        "SIMPLE_INLINE_FOR_CORRECTION",
        "_STRICT_FILTERED",
        "_FILTERED_V2",
        "_FILTERED",
    ]
    return any(m in name for m in markers)

def grep_hits(rx):
    hits = []
    for p in BASE.rglob("*"):
        if not p.is_file():
            continue
        if "SCRIPTS_USED" in p.parts:
            continue
        if p.suffix.lower() not in {".md", ".txt", ".csv"}:
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        for i, line in enumerate(text.splitlines(), start=1):
            if rx.search(line):
                hits.append((str(p.relative_to(BASE)), i, line[:240]))
                if len(hits) >= 100:
                    return hits
    return hits

teacher = sorted(p for p in BASE.rglob("*FINAL_TEACHER.md") if "SCRIPTS_USED" not in p.parts)
handoff = sorted(p for p in BASE.rglob("*FINAL_HANDOFF_MASTER.md") if "SCRIPTS_USED" not in p.parts)
old_human_hits = grep_hits(OLD_HUMAN)
broken_apos_hits = grep_hits(BROKEN_APOS)
intermediate = [p for p in BASE.rglob("*.md") if "REPORT_MATERIALS" not in p.parts and is_intermediate_transcript(p)]
nested_zip = list(BASE.rglob("*.zip"))

lines = [
    "# Audit final de cohérence du paquet",
    "",
    f"Date : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
    "",
    "## Résumé",
    "",
    f"- Fichiers `*_FINAL_TEACHER.md` : {len(teacher)}",
    f"- Fichiers `*_FINAL_HANDOFF_MASTER.md` : {len(handoff)}",
    f"- Fichiers intermédiaires restants : {len(intermediate)}",
    f"- Archives zip internes restantes : {len(nested_zip)}",
    f"- Anciennes formulations de vérification humaine : {len(old_human_hits)}",
    f"- Apostrophes coupées par annotation : {len(broken_apos_hits)}",
    "",
    "## Conclusion",
    "",
]
if not old_human_hits and not broken_apos_hits and not intermediate and not nested_zip:
    lines.append("Aucune anomalie bloquante détectée dans le paquet final.")
else:
    lines.append("Des points résiduels sont listés ci-dessous pour vérification.")

if intermediate:
    lines.append("\n## Fichiers intermédiaires restants")
    for p in intermediate[:80]:
        lines.append(f"- `{p.relative_to(BASE)}`")
if nested_zip:
    lines.append("\n## Archives zip internes restantes")
    for p in nested_zip[:80]:
        lines.append(f"- `{p.relative_to(BASE)}`")
if old_human_hits:
    lines.append("\n## Anciennes formulations détectées")
    for path, line, content in old_human_hits[:80]:
        lines.append(f"- `{path}:{line}` — {content}")
if broken_apos_hits:
    lines.append("\n## Apostrophes coupées par annotation détectées")
    for path, line, content in broken_apos_hits[:80]:
        lines.append(f"- `{path}:{line}` — {content}")

out = REPORT / "11_final_package_sanity_audit.md"
out.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"Wrote {out}")
print(f"FINAL_TEACHER={len(teacher)} HANDOFF_MASTER={len(handoff)} old_phrases={len(old_human_hits)} broken_apostrophes={len(broken_apos_hits)} intermediate={len(intermediate)} nested_zip={len(nested_zip)}")
