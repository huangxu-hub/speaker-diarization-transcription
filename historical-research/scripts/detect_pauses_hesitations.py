import argparse
import json
import re
from pathlib import Path
from collections import Counter


FILLERS = {
    "euh", "hum", "ben", "bah", "hein", "quoi", "voilà", "alors", "ouais"
}


def parse_args():
    parser = argparse.ArgumentParser(description="Detect pauses and hesitation candidates from word-level timestamps.")
    parser.add_argument("--word-speakers-json", required=True)
    parser.add_argument("--output-events", required=True)
    parser.add_argument("--output-summary", required=True)
    parser.add_argument("--short-pause", type=float, default=0.8)
    parser.add_argument("--long-pause", type=float, default=1.5)
    return parser.parse_args()


def normalize_word(w):
    w = w.lower().strip()
    w = re.sub(r"^[^\wàâçéèêëîïôûùüÿñæœ]+", "", w)
    w = re.sub(r"[^\wàâçéèêëîïôûùüÿñæœ]+$", "", w)
    return w


def fmt_time(seconds):
    seconds = float(seconds)
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:05.2f}"


def main():
    args = parse_args()

    Path(args.output_events).parent.mkdir(parents=True, exist_ok=True)
    Path(args.output_summary).parent.mkdir(parents=True, exist_ok=True)

    words = json.loads(Path(args.word_speakers_json).read_text(encoding="utf-8"))
    words = sorted(words, key=lambda w: float(w["start"]))

    events = []
    counts = Counter()

    for i in range(len(words) - 1):
        w1 = words[i]
        w2 = words[i + 1]

        end1 = float(w1["end"])
        start2 = float(w2["start"])
        gap = start2 - end1

        if gap < args.short_pause:
            continue

        speaker1 = w1.get("speaker", "UNKNOWN")
        speaker2 = w2.get("speaker", "UNKNOWN")

        prev_word = normalize_word(w1.get("text", ""))
        next_word = normalize_word(w2.get("text", ""))

        same_speaker = speaker1 == speaker2

        if gap >= args.long_pause:
            pause_type = "PAUSE_LONGUE"
            label = "[pause longue / à vérifier]"
            counts["pause_longue"] += 1
        else:
            pause_type = "PAUSE_COURTE"
            label = "[pause courte / à vérifier]"
            counts["pause_courte"] += 1

        hesitation = False

        if same_speaker and (prev_word in FILLERS or next_word in FILLERS):
            hesitation = True

        if same_speaker and gap >= args.long_pause:
            hesitation = True

        if hesitation:
            label = "[hésitation possible / à vérifier]"
            counts["hesitation_possible"] += 1

        events.append({
            "start": end1,
            "end": start2,
            "duration": gap,
            "speaker_before": speaker1,
            "speaker_after": speaker2,
            "prev_word": prev_word,
            "next_word": next_word,
            "type": pause_type,
            "label": label,
        })

    with open(args.output_events, "w", encoding="utf-8") as f:
        for ev in events:
            f.write(
                f"{ev['start']:.2f} --> {ev['end']:.2f} | "
                f"{ev['label']} | "
                f"duration={ev['duration']:.2f}s | "
                f"before={ev['speaker_before']}:{ev['prev_word']} | "
                f"after={ev['speaker_after']}:{ev['next_word']}\n"
            )

    with open(args.output_summary, "w", encoding="utf-8") as f:
        f.write("# Pause and hesitation detection summary\n\n")
        f.write(f"- input: {args.word_speakers_json}\n")
        f.write(f"- short_pause_threshold: {args.short_pause}s\n")
        f.write(f"- long_pause_threshold: {args.long_pause}s\n")
        f.write(f"- total_pause_candidates: {len(events)}\n")
        f.write(f"- pause_courte: {counts['pause_courte']}\n")
        f.write(f"- pause_longue: {counts['pause_longue']}\n")
        f.write(f"- hesitation_possible: {counts['hesitation_possible']}\n\n")

        f.write("## Notes\n\n")
        f.write("- Pauses are detected from gaps between word-level timestamps.\n")
        f.write("- Hesitations are considered candidates, not definitive annotations.\n")
        f.write("- Final validation belongs to the correction/enrichment step.\n")

    print("Saved events:", args.output_events)
    print("Saved summary:", args.output_summary)
    print("Total pause candidates:", len(events))


if __name__ == "__main__":
    main()
