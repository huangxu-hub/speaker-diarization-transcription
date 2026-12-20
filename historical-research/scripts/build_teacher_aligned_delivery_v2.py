import argparse
import re
from pathlib import Path
from collections import Counter


def parse_args():
    parser = argparse.ArgumentParser(description="Build teacher-aligned readable transcript v2.")
    parser.add_argument("--chunk-transcript", required=True)
    parser.add_argument("--audio-event-candidates", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--summary", required=True)
    return parser.parse_args()


def fmt_time(seconds):
    seconds = float(seconds)
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:05.2f}"


def clean_text(text):
    text = re.sub(r"\[REVIEW:[^\]]+\]", "", text)
    text = re.sub(r"\[(CHECK_[^\]]+|SHORT_SEGMENT|QUESTION_TURN|LOW_[^\]]+)[^\]]*\]", "", text)
    text = re.sub(r"POSSIBLE_[A-Z_]+", "", text)
    text = re.sub(r"CHECK_AUDIO", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def parse_speech_line(line):
    line = line.strip()
    if not line:
        return None

    m = re.match(
        r"^(\d+(?:\.\d+)?)\s*-->\s*(\d+(?:\.\d+)?)\s*\|\s*([^|]+)\s*\|\s*(.*)$",
        line,
    )

    if not m:
        return None

    start = float(m.group(1))
    end = float(m.group(2))
    speaker = m.group(3).strip()
    text = clean_text(m.group(4).strip())

    if not text:
        return None

    return {
        "type": "speech",
        "start": start,
        "end": end,
        "speaker": speaker,
        "text": text,
    }


def normalize_event_label(raw_type):
    t = raw_type.lower()

    if "laugh" in t or "rire" in t or "laughter" in t:
        return "[possible rire / à vérifier]"

    if "cough" in t or "toux" in t:
        return "[possible toux / à vérifier]"

    if "appla" in t:
        return "[possible applaudissement / à vérifier]"

    return "[possible son non verbal / à vérifier]"


def parse_candidate_line(line):
    line = line.strip()
    if not line:
        return None

    m = re.search(
        r"(\d+(?:\.\d+)?)\s*-->\s*(\d+(?:\.\d+)?)\s*\|\s*([^|]+)",
        line,
    )

    if not m:
        return None

    start = float(m.group(1))
    end = float(m.group(2))
    raw_type = m.group(3).strip()

    return {
        "type": "audio_event",
        "start": start,
        "end": end,
        "speaker": "AUDIO_EVENT",
        "text": normalize_event_label(raw_type),
    }


def main():
    args = parse_args()

    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    Path(args.summary).parent.mkdir(parents=True, exist_ok=True)

    records = []
    speaker_map = {}
    next_id = 1
    counts = Counter()
    max_speech_duration = 0.0

    with open(args.chunk_transcript, "r", encoding="utf-8") as f:
        for line in f:
            rec = parse_speech_line(line)

            if rec is None:
                continue

            speaker = rec["speaker"]

            if speaker not in speaker_map:
                speaker_map[speaker] = f"L{next_id}"
                next_id += 1

            rec["speaker"] = speaker_map[speaker]
            records.append(rec)
            counts["speech_segments"] += 1
            max_speech_duration = max(max_speech_duration, rec["end"] - rec["start"])

    with open(args.audio_event_candidates, "r", encoding="utf-8") as f:
        for line in f:
            rec = parse_candidate_line(line)

            if rec is None:
                continue

            records.append(rec)
            counts["audio_events"] += 1

    records.sort(key=lambda r: (r["start"], 0 if r["type"] == "speech" else 1))

    with open(args.output, "w", encoding="utf-8") as f:
        for rec in records:
            f.write(
                f"{fmt_time(rec['start'])} --> {fmt_time(rec['end'])} | "
                f"{rec['speaker']} | {rec['text']}\n\n"
            )

    with open(args.summary, "w", encoding="utf-8") as f:
        f.write("# Teacher-aligned delivery summary v2\n\n")
        f.write(f"- chunk_transcript: {args.chunk_transcript}\n")
        f.write(f"- audio_event_candidates: {args.audio_event_candidates}\n")
        f.write(f"- output: {args.output}\n")
        f.write(f"- speech_segments: {counts['speech_segments']}\n")
        f.write(f"- audio_events_possible: {counts['audio_events']}\n")
        f.write(f"- speakers: {len(speaker_map)}\n")
        f.write(f"- max_speech_segment_duration_seconds: {max_speech_duration:.2f}\n\n")

        f.write("## Speaker mapping\n\n")
        for original, mapped in speaker_map.items():
            f.write(f"- {original} -> {mapped}\n")

        f.write("\n## Notes\n\n")
        f.write("- Speech turns are kept as speech segments.\n")
        f.write("- Audio events are inserted separately using their candidate timestamps.\n")
        f.write("- Audio events are marked as possible events to verify.\n")
        f.write("- The final decision to keep or remove them belongs to the correction/enrichment step.\n")
        f.write("- Long speech turns are kept in shorter timestamped blocks to make audio verification easier.\n")

    print("Saved delivery:", args.output)
    print("Saved summary:", args.summary)


if __name__ == "__main__":
    main()
