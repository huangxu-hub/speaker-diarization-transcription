#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from pathlib import Path
import re
import subprocess

FINAL = Path("FINAL_DELIVERABLES")
REPORT = FINAL / "REPORT_MATERIALS"
NOTES = Path("notes")
SCRIPTS = Path("scripts")

# French contractions that should never be split by inline annotations.
# Example:
# C〔pause longue〕'est  -> C'est
# c〔hésitation possible〕'est -> c'est
# J〔pause longue〕'ai -> J'ai
ANN = r"(?:\s*(?:〔[^〕]+〕|\[[^\]]+\])\s*)+"

CONTRACTION_RE = re.compile(
    rf"\b([CcJjLlDdQqSsNnMmTt]){ANN}(['’][A-Za-zÀ-ÖØ-öø-ÿ]+)"
)

# Also catches "Qu〔pause〕'est" / "qu〔pause〕'il"
QU_RE = re.compile(
    rf"\b([Qq]u){ANN}(['’][A-Za-zÀ-ÖØ-öø-ÿ]+)"
)

def clean_text(text: str):
    old = text
    count = 0

    def repl(m):
        nonlocal count
        count += 1
        return m.group(1) + m.group(2)

    text = QU_RE.sub(repl, text)
    text = CONTRACTION_RE.sub(repl, text)

    # Clean weird spaces around apostrophes introduced by ASR/post-processing.
    text = re.sub(r"\b([CcJjLlDdQqSsNnMmTt])\s+(['’])", r"\1\2", text)
    text = re.sub(r"\b([Qq]u)\s+(['’])", r"\1\2", text)

    return text, count, text != old

def main():
    targets = []
    patterns = [
        "*FINAL_TEACHER.md",
        "*FILTERED_V2.md",
        "*HUMAN_READABLE_FOR_CORRECTION_STRICT.md",
        "*SIMPLE_INLINE_FOR_CORRECTION.md",
    ]

    for p in patterns:
        targets.extend(FINAL.rglob(p))

    targets = sorted(set(targets))
    changed_files = 0
    total_fixes = 0

    for path in targets:
        if not path.is_file():
            continue

        text = path.read_text(encoding="utf-8", errors="replace")
        new_text, n, changed = clean_text(text)

        if changed:
            path.write_text(new_text, encoding="utf-8")
            changed_files += 1
            total_fixes += n
            print(f"Updated {path} | contraction fixes: {n}")

    # Add note.
    NOTES.mkdir(exist_ok=True)
    note = NOTES / "pipeline_v18_broken_contractions_cleanup_fr.md"
    note.write_text("""# Pipeline v18 — nettoyage des contractions coupées par les annotations

## Objectif

La version v18 corrige un problème de lisibilité observé dans certaines transcriptions finales : des annotations comme `〔pause longue〕` ou `〔hésitation possible〕` pouvaient être insérées au milieu de contractions françaises.

Exemples corrigés :

- `C〔pause longue〕'est` devient `C'est` ;
- `c〔hésitation possible〕'est` devient `c'est` ;
- `J〔pause longue〕'ai` devient `J'ai`.

## Motivation

Ces coupures ne correspondent pas à une structure linguistique naturelle. Elles sont dues à la combinaison des timestamps au niveau des mots, de l’alignement mot-locuteur et de l’insertion automatique des annotations.

## Rôle dans la pipeline

v18 est un post-traitement de lisibilité appliqué aux versions finales lisibles. Il ne modifie pas la version technique complète, qui reste conservée pour la traçabilité.

## Conclusion

Cette étape améliore la qualité de lecture des fichiers finaux destinés à la consultation.
""", encoding="utf-8")

    # Update docs briefly.
    docs = [
        FINAL / "README_FINAL_EXPERIMENTS.md",
        FINAL / "FINAL_COVERAGE_SUMMARY.md",
        REPORT / "09_historique_detaille_pipeline_fr.md",
        REPORT / "10_quality_audit_final_teacher_outputs.md",
    ]

    add = """

## Post-traitement v18 — nettoyage des contractions

Un dernier nettoyage v18 a été appliqué aux versions lisibles afin d’éviter que des annotations automatiques apparaissent au milieu de contractions françaises comme `C'est`, `J'ai` ou `L'objectif`. Cette étape améliore la lisibilité sans modifier la version technique complète.
"""

    for d in docs:
        if d.exists():
            t = d.read_text(encoding="utf-8", errors="replace")
            if "Post-traitement v18" not in t:
                d.write_text(t.rstrip() + add + "\n", encoding="utf-8")

    # Update indexes and zip.
    (FINAL / "FINAL_FILE_INDEX.txt").write_text(
        "\n".join(sorted(str(p) for p in FINAL.rglob("*") if p.is_file())) + "\n",
        encoding="utf-8"
    )

    REPORT.mkdir(exist_ok=True)
    (REPORT / "SCRIPTS_FILE_INDEX.txt").write_text(
        "\n".join(sorted(str(p) for p in SCRIPTS.glob("*") if p.is_file())) + "\n",
        encoding="utf-8"
    )

    zip_path = Path("FINAL_DELIVERABLES_COMPLETE.zip")
    if zip_path.exists():
        zip_path.unlink()

    subprocess.run(["zip", "-r", str(zip_path), str(FINAL)], stdout=subprocess.DEVNULL, check=True)

    print("")
    print(f"Changed files: {changed_files}")
    print(f"Total contraction fixes: {total_fixes}")
    print(f"Final zip: {zip_path} ({zip_path.stat().st_size / (1024*1024):.1f} MB)")

if __name__ == "__main__":
    main()
