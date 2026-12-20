from pathlib import Path
import re

INPUT_FILE = "outputs/reference_vs_system_error_analysis_v7.md"
OUTPUT_FILE = "outputs/pipeline_v8_improvement_targets.md"


def read_text(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def extract_examples(text):
    examples = text.split("### Example ")
    parsed = []

    for block in examples[1:]:
        block = "### Example " + block

        flags = re.findall(r"- ([A-Z0-9_]+(?:_[A-Z0-9_]+)*)", block)

        ref_match = re.search(r"\*\*Reference:\*\*\n\n`([^`]+)`", block)
        ref = ref_match.group(1) if ref_match else ""

        sys_lines = re.findall(r"- overlap [0-9.]+s: `([^`]+)`", block)

        parsed.append({
            "reference": ref,
            "system": sys_lines,
            "flags": flags
        })

    return parsed


def classify_example(flags):
    flags_set = set(flags)
    categories = []

    if "VOCAL_SOUND_NOT_DETECTED_BY_SYSTEM" in flags_set:
        categories.append("missed_vocal_sound")

    if "REFERENCE_VOCAL_SOUND" in flags_set:
        categories.append("reference_vocal_sound")

    if "SHORT_REFERENCE_TURN" in flags_set:
        categories.append("short_turn")

    if "SYSTEM_SEGMENT_CONTAINS_MULTIPLE_REFERENCE_SPEAKERS" in flags_set:
        categories.append("merged_speakers")

    if any(flag.startswith("POSSIBLE_SPEAKER_MISMATCH") for flag in flags_set):
        categories.append("speaker_mismatch")

    if "QUESTION_IN_REFERENCE" in flags_set:
        categories.append("question_turn")

    if not categories:
        categories.append("other")

    return categories


def main():
    text = read_text(INPUT_FILE)
    examples = extract_examples(text)

    grouped = {
        "missed_vocal_sound": [],
        "short_turn": [],
        "merged_speakers": [],
        "speaker_mismatch": [],
        "question_turn": [],
        "other": []
    }

    for ex in examples:
        categories = classify_example(ex["flags"])

        for cat in categories:
            if cat in grouped:
                grouped[cat].append(ex)

    lines = []
    lines.append("# Pipeline v8 — Improvement targets from AMI reference comparison")
    lines.append("")
    lines.append("This file summarizes the main error types observed by comparing the AMI manual reference with the automatic pipeline output.")
    lines.append("")
    lines.append("The goal is to identify what the automatic pipeline should improve or flag for manual verification.")
    lines.append("")

    sections = [
        ("missed_vocal_sound", "Missed vocal sounds"),
        ("short_turn", "Short turns / interruptions"),
        ("merged_speakers", "System segments containing multiple reference speakers"),
        ("speaker_mismatch", "Possible speaker mismatch"),
        ("question_turn", "Question turns"),
        ("other", "Other flagged cases"),
    ]

    for key, title in sections:
        items = grouped[key]

        lines.append(f"## {title}")
        lines.append("")
        lines.append(f"Number of examples: {len(items)}")
        lines.append("")

        for i, ex in enumerate(items[:10], start=1):
            lines.append(f"### Example {i}")
            lines.append("")
            lines.append("Reference:")
            lines.append("")
            lines.append(f"`{ex['reference']}`")
            lines.append("")
            lines.append("System overlap:")
            lines.append("")

            if ex["system"]:
                for sys in ex["system"][:3]:
                    lines.append(f"- `{sys}`")
            else:
                lines.append("- No overlapping system segment found.")

            lines.append("")
            lines.append("Flags:")
            lines.append("")

            for flag in sorted(set(ex["flags"])):
                lines.append(f"- {flag}")

            lines.append("")

    Path(OUTPUT_FILE).parent.mkdir(parents=True, exist_ok=True)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print("Saved:", OUTPUT_FILE)


if __name__ == "__main__":
    main()
