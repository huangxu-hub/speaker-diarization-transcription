import re
import argparse
from pathlib import Path
from collections import defaultdict, Counter


DEFAULT_DIARIZATION = "outputs/ami_diarization_best.txt"
NUM4_DIARIZATION = "outputs/ami_diarization_num4.txt"
DEFAULT_TRANSCRIPT = "outputs/ami_chunk_level_speaker_review_v6.txt"

OUTPUT_FILE = "outputs/ami_transcript_disagreement_review_v11_1.txt"
SUMMARY_FILE = "outputs/ami_transcript_disagreement_review_v11_1_summary.md"

MIN_OVERLAP = 0.01
LOW_CONFIDENCE_RATIO = 0.60
SECOND_SPEAKER_RATIO = 0.25
AMBIGUOUS_MAPPING_THRESHOLD = 0.80
SHORT_SEGMENT_THRESHOLD = 1.0


def parse_transcript_line(line):
    pattern = r"([0-9.]+)\s+-->\s+([0-9.]+)\s+\|\s+([^|]+)\s+\|\s+(.*)"
    match = re.match(pattern, line.strip())

    if not match:
        return None

    return {
        "start": float(match.group(1)),
        "end": float(match.group(2)),
        "speaker": match.group(3).strip(),
        "text": match.group(4).strip(),
        "raw": line.strip()
    }


def read_transcript(path):
    rows = []

    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            parsed = parse_transcript_line(line)

            if parsed:
                rows.append(parsed)
            else:
                rows.append({"raw_non_segment": line.rstrip("\n")})

    return rows


def read_diarization(path):
    rows = []

    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()

            match = re.match(
                r"([0-9.]+)\s+-->\s+([0-9.]+)\s+(SPEAKER_\d+)",
                line
            )

            if not match:
                continue

            start = float(match.group(1))
            end = float(match.group(2))
            speaker = match.group(3)

            if end > start:
                rows.append({
                    "start": start,
                    "end": end,
                    "speaker": speaker
                })

    return rows


def overlap(a_start, a_end, b_start, b_end):
    return max(0.0, min(a_end, b_end) - max(a_start, b_start))


def duration(row):
    return max(0.0, row["end"] - row["start"])


def assign_label(start, end, diarization):
    overlaps = defaultdict(float)

    for seg in diarization:
        ov = overlap(start, end, seg["start"], seg["end"])

        if ov >= MIN_OVERLAP:
            overlaps[seg["speaker"]] += ov

    if not overlaps:
        return "NO_LABEL", 0.0, {}, ["NO_DIARIZATION_OVERLAP"]

    sorted_items = sorted(overlaps.items(), key=lambda x: x[1], reverse=True)
    total_duration = max(0.001, end - start)

    main_label = sorted_items[0][0]
    main_overlap = sorted_items[0][1]
    main_ratio = main_overlap / total_duration

    tags = []

    if main_ratio < LOW_CONFIDENCE_RATIO:
        tags.append("LOW_DIARIZATION_CONFIDENCE")

    if len(sorted_items) > 1:
        second_ratio = sorted_items[1][1] / total_duration

        if second_ratio >= SECOND_SPEAKER_RATIO:
            tags.append("POSSIBLE_OVERLAP_OR_BOUNDARY")

    return main_label, main_ratio, dict(overlaps), tags


def build_label_mapping(source_diarization, target_diarization):
    table = defaultdict(lambda: defaultdict(float))

    for src in source_diarization:
        for tgt in target_diarization:
            ov = overlap(src["start"], src["end"], tgt["start"], tgt["end"])

            if ov > 0:
                table[src["speaker"]][tgt["speaker"]] += ov

    mapping = {}
    purity = {}

    for src_label, target_counts in table.items():
        total = sum(target_counts.values())

        if total <= 0:
            continue

        best_target, best_value = max(target_counts.items(), key=lambda x: x[1])
        mapping[src_label] = best_target
        purity[src_label] = best_value / total

    return mapping, purity, table


def format_mapping_table(mapping, purity, table):
    lines = []
    lines.append("## Mapping num_speakers=4 labels to default labels")
    lines.append("")
    lines.append("| num4 label | mapped default label | purity | interpretation | details |")
    lines.append("|---|---|---:|---|---|")

    for src_label in sorted(table.keys()):
        total = sum(table[src_label].values())
        mapped = mapping.get(src_label, "UNKNOWN")
        p = purity.get(src_label, 0.0)

        if p < AMBIGUOUS_MAPPING_THRESHOLD:
            interpretation = "ambiguous mapping"
        else:
            interpretation = "stable mapping"

        details = []

        for tgt_label, value in sorted(table[src_label].items()):
            percent = value / total * 100 if total > 0 else 0
            details.append(f"{tgt_label}: {value:.2f}s ({percent:.1f}%)")

        lines.append(
            f"| {src_label} | {mapped} | {p * 100:.1f}% | {interpretation} | {'; '.join(details)} |"
        )

    lines.append("")
    return "\n".join(lines)


def add_tags(raw_line, tags, notes):
    if not tags:
        return raw_line

    unique_tags = []
    for tag in tags:
        if tag not in unique_tags:
            unique_tags.append(tag)

    tag_text = " [V11.1: " + " / ".join(unique_tags) + "]"

    if notes:
        note_text = " {" + " ; ".join(notes) + "}"
    else:
        note_text = ""

    return raw_line + tag_text + note_text


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--default-diarization", default=DEFAULT_DIARIZATION)
    parser.add_argument("--num4-diarization", default=NUM4_DIARIZATION)
    parser.add_argument("--transcript", default=DEFAULT_TRANSCRIPT)
    parser.add_argument("--output", default=OUTPUT_FILE)
    parser.add_argument("--summary", default=SUMMARY_FILE)

    args = parser.parse_args()

    default_diar = read_diarization(args.default_diarization)
    num4_diar = read_diarization(args.num4_diarization)
    transcript_rows = read_transcript(args.transcript)

    num4_to_default, mapping_purity, mapping_table = build_label_mapping(
        num4_diar,
        default_diar
    )

    output_lines = []
    tag_counter = Counter()
    examples = []

    for row in transcript_rows:
        if "raw_non_segment" in row:
            output_lines.append(row["raw_non_segment"])
            continue

        start = row["start"]
        end = row["end"]
        seg_duration = duration(row)

        default_label, default_ratio, default_overlaps, default_tags = assign_label(
            start, end, default_diar
        )

        num4_label, num4_ratio, num4_overlaps, num4_tags = assign_label(
            start, end, num4_diar
        )

        mapped_num4_label = num4_to_default.get(num4_label, "NO_MAPPING")
        num4_purity = mapping_purity.get(num4_label, 0.0)

        tags = []
        notes = []

        tags.extend(default_tags)
        tags.extend(num4_tags)

        # Important: if num4 label mapping itself is ambiguous, do not blindly flag every segment as disagreement.
        if num4_purity < AMBIGUOUS_MAPPING_THRESHOLD:
            tags.append("AMBIGUOUS_NUM4_CLUSTER")

            notes.append(
                f"num4={num4_label} has ambiguous mapping purity {num4_purity:.2f}"
            )

        disagreement = mapped_num4_label != default_label

        # High priority disagreement only if local conditions make it suspicious
        if disagreement:
            if (
                seg_duration <= SHORT_SEGMENT_THRESHOLD
                or default_ratio < LOW_CONFIDENCE_RATIO
                or num4_ratio < LOW_CONFIDENCE_RATIO
                or "POSSIBLE_OVERLAP_OR_BOUNDARY" in default_tags
                or "POSSIBLE_OVERLAP_OR_BOUNDARY" in num4_tags
            ):
                tags.append("HIGH_PRIORITY_DIARIZATION_DISAGREEMENT")
                tags.append("CHECK_SPEAKER")

                notes.append(
                    f"default={default_label}({default_ratio:.2f}), "
                    f"num4={num4_label}->mapped:{mapped_num4_label}({num4_ratio:.2f})"
                )
            else:
                tags.append("LOW_PRIORITY_DIARIZATION_DIFFERENCE")

                notes.append(
                    f"default={default_label}, num4={num4_label}->mapped:{mapped_num4_label}"
                )

        if default_ratio < LOW_CONFIDENCE_RATIO or num4_ratio < LOW_CONFIDENCE_RATIO:
            tags.append("LOW_CONFIDENCE_ALIGNMENT")
            tags.append("CHECK_BOUNDARY")

        if seg_duration <= SHORT_SEGMENT_THRESHOLD:
            tags.append("SHORT_SEGMENT")
            tags.append("CHECK_SPEAKER")

        unique_tags = []
        for tag in tags:
            if tag not in unique_tags:
                unique_tags.append(tag)

        for tag in unique_tags:
            tag_counter[tag] += 1

        enhanced_line = add_tags(row["raw"], unique_tags, notes)
        output_lines.append(enhanced_line)

        # Put only useful examples in summary
        if (
            "HIGH_PRIORITY_DIARIZATION_DISAGREEMENT" in unique_tags
            or "LOW_CONFIDENCE_ALIGNMENT" in unique_tags
            or "POSSIBLE_OVERLAP_OR_BOUNDARY" in unique_tags
            or "SHORT_SEGMENT" in unique_tags
        ):
            examples.append({
                "line": row["raw"],
                "tags": unique_tags,
                "notes": notes
            })

    Path(args.output).parent.mkdir(parents=True, exist_ok=True)

    with open(args.output, "w", encoding="utf-8") as f:
        for line in output_lines:
            f.write(line + "\n")

    summary_lines = []
    summary_lines.append("# Pipeline v11.1 — Refined diarization disagreement summary")
    summary_lines.append("")
    summary_lines.append("This analysis compares two diarization configurations:")
    summary_lines.append("")
    summary_lines.append("- default configuration")
    summary_lines.append("- num_speakers=4 configuration")
    summary_lines.append("")
    summary_lines.append("Unlike v9, this method does not require AMI reference annotations.")
    summary_lines.append("")
    summary_lines.append("Compared with v11, this version reduces over-flagging by distinguishing high-priority and low-priority disagreements.")
    summary_lines.append("")
    summary_lines.append(format_mapping_table(num4_to_default, mapping_purity, mapping_table))

    summary_lines.append("## Tag counts")
    summary_lines.append("")
    summary_lines.append("| Tag | Count |")
    summary_lines.append("|---|---:|")

    for tag, count in tag_counter.most_common():
        summary_lines.append(f"| {tag} | {count} |")

    summary_lines.append("")
    summary_lines.append("## High-priority example flagged segments")
    summary_lines.append("")

    for i, ex in enumerate(examples[:30], start=1):
        summary_lines.append(f"### Example {i}")
        summary_lines.append("")
        summary_lines.append("System line:")
        summary_lines.append("")
        summary_lines.append(f"`{ex['line']}`")
        summary_lines.append("")
        summary_lines.append("Tags:")
        summary_lines.append("")
        for tag in ex["tags"]:
            summary_lines.append(f"- {tag}")

        if ex["notes"]:
            summary_lines.append("")
            summary_lines.append("Notes:")
            summary_lines.append("")
            for note in ex["notes"]:
                summary_lines.append(f"- {note}")

        summary_lines.append("")

    with open(args.summary, "w", encoding="utf-8") as f:
        f.write("\n".join(summary_lines))

    print("Saved:", args.output)
    print("Saved summary:", args.summary)


if __name__ == "__main__":
    main()
