import argparse
import csv
import re
from pathlib import Path
from collections import Counter


def parse_args():
    parser = argparse.ArgumentParser(description="Detect speech overlap candidates.")
    parser.add_argument("--rttm", required=True)
    parser.add_argument("--chunk-transcript", required=True)
    parser.add_argument("--audio-event-classification-csv", required=False, default=None)
    parser.add_argument("--output-events", required=True)
    parser.add_argument("--output-summary", required=True)
    parser.add_argument("--min-overlap", type=float, default=0.20)
    parser.add_argument("--interruption-gap", type=float, default=0.25)
    parser.add_argument("--merge-gap", type=float, default=0.30)
    return parser.parse_args()


def fmt_time(seconds):
    seconds = float(seconds)
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:05.2f}"


def read_rttm(path):
    segments = []

    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            parts = line.strip().split()

            if len(parts) < 8:
                continue

            start = float(parts[3])
            duration = float(parts[4])
            speaker = parts[7]

            segments.append({
                "start": start,
                "end": start + duration,
                "speaker": speaker,
                "source": "rttm",
            })

    return sorted(segments, key=lambda x: (x["start"], x["end"]))


def parse_chunk_line(line):
    line = line.strip()
    if not line:
        return None

    m = re.match(
        r"^(\d+(?:\.\d+)?)\s*-->\s*(\d+(?:\.\d+)?)\s*\|\s*([^|]+)\s*\|\s*(.*)$",
        line,
    )

    if not m:
        return None

    return {
        "start": float(m.group(1)),
        "end": float(m.group(2)),
        "speaker": m.group(3).strip(),
        "text": m.group(4).strip(),
        "source": "chunk",
    }


def read_chunks(path):
    chunks = []

    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            rec = parse_chunk_line(line)
            if rec:
                chunks.append(rec)

    return sorted(chunks, key=lambda x: (x["start"], x["end"]))


def overlap_duration(a_start, a_end, b_start, b_end):
    return max(0.0, min(a_end, b_end) - max(a_start, b_start))


def detect_rttm_overlaps(rttm_segments, min_overlap):
    events = []

    for i in range(len(rttm_segments)):
        a = rttm_segments[i]

        for j in range(i + 1, len(rttm_segments)):
            b = rttm_segments[j]

            if b["start"] > a["end"]:
                break

            if a["speaker"] == b["speaker"]:
                continue

            ov = overlap_duration(a["start"], a["end"], b["start"], b["end"])

            if ov >= min_overlap:
                events.append({
                    "start": max(a["start"], b["start"]),
                    "end": min(a["end"], b["end"]),
                    "type": "DIARIZATION_OVERLAP",
                    "speaker_info": f"{a['speaker']} + {b['speaker']}",
                    "confidence": "forte",
                    "details": f"overlap={ov:.2f}s from RTTM diarization",
                })

    return events


def detect_turn_overlaps_or_interruptions(chunks, interruption_gap):
    events = []

    for i in range(len(chunks) - 1):
        a = chunks[i]
        b = chunks[i + 1]

        if a["speaker"] == b["speaker"]:
            continue

        gap = b["start"] - a["end"]

        if gap <= interruption_gap:
            start = max(0.0, min(a["end"], b["start"]))
            end = max(a["end"], b["start"])

            if end <= start:
                start = min(a["start"], b["start"])
                end = max(a["end"], b["end"])

            if gap < 0:
                event_type = "TURN_OVERLAP"
                detail = f"negative_gap={gap:.2f}s between turns"
            else:
                event_type = "POSSIBLE_INTERRUPTION"
                detail = f"short_gap={gap:.2f}s between turns"

            events.append({
                "start": start,
                "end": end,
                "type": event_type,
                "speaker_info": f"{a['speaker']} -> {b['speaker']}",
                "confidence": "moyenne",
                "details": detail,
            })

    return events


def load_audio_event_speech_overlaps(path):
    events = []

    if not path:
        return events

    p = Path(path)
    if not p.exists():
        return events

    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)

        for row in reader:
            speech_overlap = str(row.get("speech_overlap", "")).lower() in {
                "true", "1", "yes", "oui"
            }

            if not speech_overlap:
                continue

            predicted = row.get("predicted_event", "unknown")
            score = row.get("target_score", "")
            status = row.get("status", "")

            events.append({
                "start": float(row["start"]),
                "end": float(row["end"]),
                "type": "AUDIO_EVENT_SPEECH_OVERLAP",
                "speaker_info": "unknown speakers",
                "confidence": "à vérifier",
                "details": f"audio_event={predicted}, score={score}, status={status}, speech_overlap=True",
            })

    return events


def merge_similar_events(events, merge_gap):
    if not events:
        return []

    events = sorted(events, key=lambda x: (x["start"], x["end"]))
    merged = []

    current = events[0].copy()
    current["types"] = {current["type"]}
    current["details_list"] = [current["details"]]
    current["speaker_infos"] = {current["speaker_info"]}

    for ev in events[1:]:
        close_or_overlap = ev["start"] <= current["end"] + merge_gap

        if close_or_overlap:
            current["end"] = max(current["end"], ev["end"])
            current["types"].add(ev["type"])
            current["details_list"].append(ev["details"])
            current["speaker_infos"].add(ev["speaker_info"])

            if current["confidence"] != "forte" and ev["confidence"] == "forte":
                current["confidence"] = "forte"
        else:
            merged.append(current)
            current = ev.copy()
            current["types"] = {current["type"]}
            current["details_list"] = [current["details"]]
            current["speaker_infos"] = {current["speaker_info"]}

    merged.append(current)

    final = []

    for ev in merged:
        final.append({
            "start": ev["start"],
            "end": ev["end"],
            "type": " + ".join(sorted(ev["types"])),
            "speaker_info": " / ".join(sorted(ev["speaker_infos"])),
            "confidence": ev["confidence"],
            "details": " ; ".join(ev["details_list"]),
        })

    return final


def main():
    args = parse_args()

    Path(args.output_events).parent.mkdir(parents=True, exist_ok=True)
    Path(args.output_summary).parent.mkdir(parents=True, exist_ok=True)

    rttm_segments = read_rttm(args.rttm)
    chunks = read_chunks(args.chunk_transcript)

    events = []
    events.extend(detect_rttm_overlaps(rttm_segments, args.min_overlap))
    events.extend(detect_turn_overlaps_or_interruptions(chunks, args.interruption_gap))
    events.extend(load_audio_event_speech_overlaps(args.audio_event_classification_csv))

    merged_events = merge_similar_events(events, args.merge_gap)

    counts = Counter(ev["type"] for ev in merged_events)

    with open(args.output_events, "w", encoding="utf-8") as f:
        for ev in merged_events:
            f.write(
                f"{ev['start']:.2f} --> {ev['end']:.2f} | "
                f"[chevauchement parole possible / {ev['confidence']} / à vérifier] | "
                f"type={ev['type']} | speakers={ev['speaker_info']} | {ev['details']}\n"
            )

    with open(args.output_summary, "w", encoding="utf-8") as f:
        f.write("# Speech overlap detection summary\n\n")
        f.write(f"- rttm: {args.rttm}\n")
        f.write(f"- chunk_transcript: {args.chunk_transcript}\n")
        f.write(f"- audio_event_classification_csv: {args.audio_event_classification_csv}\n")
        f.write(f"- min_overlap: {args.min_overlap}s\n")
        f.write(f"- interruption_gap: {args.interruption_gap}s\n")
        f.write(f"- merge_gap: {args.merge_gap}s\n")
        f.write(f"- total_overlap_candidates: {len(merged_events)}\n\n")

        f.write("## Counts\n\n")
        for key, value in counts.items():
            f.write(f"- {key}: {value}\n")

        f.write("\n## Notes\n\n")
        f.write("- These are candidates, not final annotations.\n")
        f.write("- DIARIZATION_OVERLAP is based on overlapping speaker segments in RTTM.\n")
        f.write("- POSSIBLE_INTERRUPTION is based on very short gaps between different speakers.\n")
        f.write("- AUDIO_EVENT_SPEECH_OVERLAP comes from the v10D audio event classifier.\n")
        f.write("- Final validation belongs to the correction/enrichment step.\n")

    print("Saved overlap candidates:", args.output_events)
    print("Saved summary:", args.output_summary)
    print("Total candidates:", len(merged_events))


if __name__ == "__main__":
    main()
