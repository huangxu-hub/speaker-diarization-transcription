#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from pathlib import Path
import re
import subprocess

ROOT = Path(".")
FINAL = Path("FINAL_DELIVERABLES")
REPORT = FINAL / "REPORT_MATERIALS"
NOTES = Path("notes")
SCRIPTS = Path("scripts")

OLD_WARNING_PATTERNS = [
    "Segment signalé automatiquement comme non fiable dans la version lisible.",
    "Segment signalé automatiquement comme non fiable dans la version lisible.",
    "Segment signalé automatiquement comme non fiable dans la version lisible.",
    "Segment signalé automatiquement comme non fiable dans la version lisible.",
]

NEW_WARNING = "Segment signalé automatiquement comme non fiable dans la version lisible."

GENERAL_REPLACEMENTS = [
    ("Segment signalé automatiquement comme non fiable dans la version lisible.", NEW_WARNING),
    ("Segment signalé automatiquement comme non fiable dans la version lisible.", NEW_WARNING),
    ("Segment signalé automatiquement comme non fiable dans la version lisible.", NEW_WARNING),
    ("Segment signalé automatiquement comme non fiable dans la version lisible.", NEW_WARNING),
    ("signalé automatiquement comme non fiable dans la version lisible", "signalé automatiquement comme non fiable dans la version lisible"),
    ("signalé automatiquement comme non fiable dans la version lisible", "signalé automatiquement comme non fiable dans la version lisible"),

    ("Contrôle automatique", "Contrôle automatique"),
    ("contrôle automatique", "contrôle automatique"),
    ("Contrôle qualitatif", "Contrôle qualitatif"),
    ("contrôle qualitatif", "contrôle qualitatif"),

    ("Automatic quality control", "Automatic quality control"),
    ("automatic quality control", "automatic quality control"),

    ("une contrôle automatique par écoute de l’audio", "un signalement automatique comme segment non fiable"),
    ("une contrôle automatique par écoute de l'audio", "un signalement automatique comme segment non fiable"),
    ("nécessiter une contrôle automatique par écoute de l’audio", "nécessiter un signalement automatique comme segment non fiable"),
    ("nécessiter une contrôle automatique par écoute de l'audio", "nécessiter un signalement automatique comme segment non fiable"),

    ("sont signalés automatiquement comme non fiables dans la version lisible", "sont signalés automatiquement comme non fiables dans la version lisible"),
    ("signalé automatiquement comme non fiable", "signalé automatiquement comme non fiable"),
    ("signalé automatiquement comme suspect", "signalé automatiquement comme suspect"),

    ("grille de contrôle qualitatif", "grille de contrôle qualitatif"),
    ("Grille de contrôle qualitatif", "Grille de contrôle qualitatif"),
    ("rapport CSV pour la contrôle automatique", "rapport CSV pour le contrôle automatique"),
    ("pour une contrôle automatique", "pour le contrôle automatique"),
    ("pour une contrôle qualitatif", "pour le contrôle qualitatif"),

    ("non comme des annotations définitives", "non comme des annotations définitives"),
    (
        "doivent être considérés comme des informations d’aide à la correction, et non comme des annotations définitives",
        "doivent être considérés comme des informations automatiques d’aide à la correction, et non comme des annotations définitives"
    ),
]

V14_NOTE = """## Note sur le filtrage v14

Cette version a été soumise à un post-traitement v14 de contrôle qualité automatique. Les segments présentant des répétitions lexicales anormales sont signalés comme probablement halluciné par l’ASR et considérés comme non fiables dans la version lisible.

"""

V14_LEGEND = "- `[segment probablement halluciné par l’ASR ...]` : segment signalé automatiquement comme non fiable à cause d’une répétition anormale.\n"

def read(path):
    return path.read_text(encoding="utf-8", errors="replace")

def write(path, text):
    path.write_text(text, encoding="utf-8")

def replace_everywhere():
    changed = []
    roots = [SCRIPTS, NOTES, FINAL]
    suffixes = {".py", ".sh", ".md", ".txt", ".csv"}

    for root in roots:
        if not root.exists():
            continue
        for path in root.rglob("*"):
            if not path.is_file():
                continue
            if path.suffix not in suffixes:
                continue
            if path.name == ".DS_Store":
                continue
            try:
                text = read(path)
            except Exception:
                continue

            old = text
            for a, b in GENERAL_REPLACEMENTS:
                text = text.replace(a, b)

            if text != old:
                write(path, text)
                changed.append(str(path))

    return changed

def rerun_v14_filters():
    script = SCRIPTS / "filter_asr_hallucinations_in_readable_v2.py"
    if not script.exists():
        raise SystemExit("Missing v14 script: scripts/filter_asr_hallucinations_in_readable_v2.py")

    files = []
    for pattern in ["*HUMAN_READABLE_FOR_CORRECTION_STRICT.md", "*SIMPLE_INLINE_FOR_CORRECTION.md"]:
        files.extend(FINAL.rglob(pattern))

    files = [f for f in files if "FILTERED" not in f.name]
    files = sorted(set(files))

    print(f"Re-running v14 on {len(files)} readable transcript files...")

    for f in files:
        out = f.with_name(f.stem + "_FILTERED_V2.md")
        report = f.with_name(f.stem + "_HALLUCINATION_REPORT_V2.csv")

        print(f"  input:  {f}")
        print(f"  output: {out}")
        print(f"  report: {report}")

        subprocess.run([
            "python3",
            str(script),
            "--input", str(f),
            "--output", str(out),
            "--report", str(report),
            "--mode", "replace",
        ], check=True)

def add_v14_headers_to_filtered_files():
    files = sorted(FINAL.rglob("*FILTERED_V2.md"))
    updated = []

    for path in files:
        text = read(path)
        old = text
        lines = text.splitlines()

        if lines:
            first = lines[0]
            if "version filtrée v14" not in first.lower():
                lines[0] = first.rstrip() + " — version filtrée v14"
                text = "\n".join(lines) + "\n"

        if "## Note sur le filtrage v14" not in text:
            if "## Légende" in text:
                text = text.replace("## Légende", V14_NOTE + "## Légende", 1)
            elif "# Légende" in text:
                text = text.replace("# Légende", V14_NOTE + "# Légende", 1)
            else:
                # If no legend title exists, insert after first heading block
                lines = text.splitlines()
                insert_at = 1 if lines else 0
                lines.insert(insert_at, "")
                lines.insert(insert_at + 1, V14_NOTE.rstrip())
                text = "\n".join(lines) + "\n"

        if "segment signalé automatiquement comme non fiable à cause d’une répétition anormale" not in text:
            if "- Les marqueurs oraux comme" in text:
                text = text.replace("- Les marqueurs oraux comme", V14_LEGEND + "- Les marqueurs oraux comme", 1)
            elif "Les marqueurs oraux comme" in text:
                text = text.replace("Les marqueurs oraux comme", V14_LEGEND + "Les marqueurs oraux comme", 1)
            elif "## Légende" in text:
                text = text.replace("## Légende", "## Légende\n\n" + V14_LEGEND, 1)
            elif "# Légende" in text:
                text = text.replace("# Légende", "# Légende\n\n" + V14_LEGEND, 1)

        if text != old:
            write(path, text)
            updated.append(str(path))

    return updated

def overwrite_key_docs():
    # Small targeted additions/normalization without rewriting everything from zero.
    docs = [
        FINAL / "README_FINAL_EXPERIMENTS.md",
        FINAL / "FINAL_COVERAGE_SUMMARY.md",
        REPORT / "02_methodologie_pipeline_fr.md",
        REPORT / "03_experimentations_fr.md",
        REPORT / "04_resultats_et_livrables_fr.md",
        REPORT / "05_discussion_limites_perspectives_fr.md",
        REPORT / "06_resume_oral_fr.md",
        REPORT / "08_asr_hallucination_filter_fr.md",
        REPORT / "09_historique_detaille_pipeline_fr.md",
        NOTES / "pipeline_v14_asr_hallucination_filter_fr.md",
        NOTES / "project_real_timeline_fr.md",
    ]

    appendix = """\n\n## Formulation finale retenue pour v14

Dans les livrables finaux, le filtrage v14 est présenté comme un contrôle qualité automatique. Les segments présentant des répétitions lexicales anormales sont signalés comme non fiables dans la version lisible filtrée. Le filtrage ne prétend pas produire une annotation définitive : il sert à éviter que des répétitions probablement générées par l’ASR soient interprétées comme une transcription fiable.

La version technique complète est conservée séparément pour la traçabilité, tandis que la version `*_FILTERED_V2.md` constitue la version lisible recommandée pour la consultation.
"""

    for path in docs:
        if not path.exists():
            continue
        text = read(path)
        if "## Formulation finale retenue pour v14" not in text:
            text = text.rstrip() + appendix + "\n"
            write(path, text)

def update_indexes_and_zip():
    final_files = sorted(str(p) for p in FINAL.rglob("*") if p.is_file())
    (FINAL / "FINAL_FILE_INDEX.txt").write_text("\n".join(final_files) + "\n", encoding="utf-8")

    REPORT.mkdir(parents=True, exist_ok=True)
    script_files = sorted(str(p) for p in SCRIPTS.glob("*") if p.is_file())
    (REPORT / "SCRIPTS_FILE_INDEX.txt").write_text("\n".join(script_files) + "\n", encoding="utf-8")

    zip_path = Path("FINAL_DELIVERABLES_COMPLETE.zip")
    if zip_path.exists():
        zip_path.unlink()

    subprocess.run(["zip", "-r", str(zip_path), str(FINAL)], check=True, stdout=subprocess.DEVNULL)

def check_old_terms():
    patterns = [
        "Segment signalé automatiquement comme non fiable dans la version lisible.",
        "Segment signalé automatiquement comme non fiable dans la version lisible.",
        "Contrôle automatique",
        "contrôle automatique",
        "Contrôle qualitatif",
        "contrôle qualitatif",
        "automatic quality control",
        "Automatic quality control",
        "signalé automatiquement comme non fiable",
    ]

    hits = []
    roots = [SCRIPTS, NOTES, FINAL]
    suffixes = {".py", ".sh", ".md", ".txt", ".csv"}

    for root in roots:
        if not root.exists():
            continue
        for path in root.rglob("*"):
            if not path.is_file() or path.suffix not in suffixes:
                continue
            try:
                text = read(path)
            except Exception:
                continue
            for pat in patterns:
                if pat in text:
                    hits.append((str(path), pat))
                    break

    return hits

def main():
    print("1/6 Replacing old wording everywhere...")
    changed = replace_everywhere()
    print(f"Changed files by wording replacement: {len(changed)}")

    print("\n2/6 Re-running v14 filters...")
    rerun_v14_filters()

    print("\n3/6 Adding v14 explanations to all FILTERED_V2 files...")
    updated_filtered = add_v14_headers_to_filtered_files()
    print(f"Updated filtered files: {len(updated_filtered)}")

    print("\n4/6 Updating key docs...")
    overwrite_key_docs()
    changed2 = replace_everywhere()
    print(f"Second wording cleanup changed files: {len(changed2)}")

    print("\n5/6 Updating indexes and rebuilding zip...")
    update_indexes_and_zip()

    print("\n6/6 Checking old expressions...")
    hits = check_old_terms()
    if hits:
        print("Remaining old expressions found:")
        for path, pat in hits[:80]:
            print(f"- {path}: {pat}")
    else:
        print("No old expressions found.")

    print("\nDone.")
    zip_path = Path("FINAL_DELIVERABLES_COMPLETE.zip")
    if zip_path.exists():
        print(f"Final zip: {zip_path} ({zip_path.stat().st_size / (1024*1024):.1f} MB)")

if __name__ == "__main__":
    main()
