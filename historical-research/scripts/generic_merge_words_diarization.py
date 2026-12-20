import argparse
import json
import re
from pathlib import Path


def parse_args():
    parser = argparse.ArgumentParser(description="Merge Whisper words with diarization RTTM.")
    parser.add_argument("--words-json", required=True)
    parser.add_argument("--rttm", required=True)
    parser.add_argument("--output-chunks", required=True)
    parser.add_argument("--output-words", required=True)
    parser.add_argument("--summary", required=True)
    parser.add_argument("--max-gap", type=float, default=1.2)
    parser.add_argument("--max-turn-duration", type=float, default=45.0)
    parser.add_argument("--max-turn-chars", type=int, default=600)
    return parser.parse_args()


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
            })

    return segments


def read_words(path):
    with open(path, "r", encoding="utf-8") as f:
        result = json.load(f)

    words = []

    for seg in result.get("segments", []):
        for word in seg.get("words", []):
            start = word.get("start")
            end = word.get("end")
            text = word.get("word", "").strip()

            if start is None or end is None or not text:
                continue

            start = float(start)
            end = float(end)

            if end <= start:
                end = start + 0.05

            words.append({
                "start": start,
                "end": end,
                "text": text,
            })

    return words


def overlap(a_start, a_end, b_start, b_end):
    return max(0.0, min(a_end, b_end) - max(a_start, b_start))


def assign_speaker(word, diar_segments):
    best_speaker = "UNKNOWN"
    best_overlap = 0.0

    for seg in diar_segments:
        ov = overlap(word["start"], word["end"], seg["start"], seg["end"])

        if ov > best_overlap:
            best_overlap = ov
            best_speaker = seg["speaker"]

    if best_overlap > 0:
        return best_speaker

    midpoint = (word["start"] + word["end"]) / 2
    nearest = None
    nearest_distance = 999999

    for seg in diar_segments:
        if midpoint < seg["start"]:
            distance = seg["start"] - midpoint
        elif midpoint > seg["end"]:
            distance = midpoint - seg["end"]
        else:
            distance = 0

        if distance < nearest_distance:
            nearest_distance = distance
            nearest = seg

    if nearest and nearest_distance <= 0.8:
        return nearest["speaker"]

    return "UNKNOWN"


def clean_space(text):
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\s+([,.?!:;])", r"\1", text)
    return text


def make_chunks(words, max_gap, max_turn_duration, max_turn_chars):
    chunks = []
    current = None

    for word in words:
        if current is None:
            current = {
                "start": word["start"],
                "end": word["end"],
                "speaker": word["speaker"],
                "texts": [word["text"]],
            }
            continue

        gap = word["start"] - current["end"]
        same_speaker = word["speaker"] == current["speaker"]
        duration_if_merged = word["end"] - current["start"]
        chars_if_merged = len(clean_space(" ".join(current["texts"] + [word["text"]])))

        can_merge = (
            same_speaker
            and gap <= max_gap
            and duration_if_merged <= max_turn_duration
            and chars_if_merged <= max_turn_chars
        )

        if can_merge:
            current["end"] = word["end"]
            current["texts"].append(word["text"])
        else:
            chunks.append(current)
            current = {
                "start": word["start"],
                "end": word["end"],
                "speaker": word["speaker"],
                "texts": [word["text"]],
            }

    if current:
        chunks.append(current)

    return chunks


def chunk_tags(chunk):
    tags = []
    duration = chunk["end"] - chunk["start"]
    text = clean_space(" ".join(chunk["texts"]))
    word_count = len(text.split())

    if chunk["speaker"] == "UNKNOWN":
        tags.append("CHECK_SPEAKER")

    if duration < 0.8 or word_count <= 2:
        tags.append("SHORT_SEGMENT")
        tags.append("CHECK_SPEAKER")

    if text.endswith("?"):
        tags.append("QUESTION_TURN")

    return sorted(set(tags))


def main():
    args = parse_args()

    Path(args.output_chunks).parent.mkdir(parents=True, exist_ok=True)

    diar_segments = read_rttm(args.rttm)
    words = read_words(args.words_json)

    for word in words:
        word["speaker"] = assign_speaker(word, diar_segments)

    chunks = make_chunks(
        words,
        max_gap=args.max_gap,
        max_turn_duration=args.max_turn_duration,
        max_turn_chars=args.max_turn_chars,
    )

    with open(args.output_words, "w", encoding="utf-8") as f:
        json.dump(words, f, ensure_ascii=False, indent=2)

    with open(args.output_chunks, "w", encoding="utf-8") as f:
        for chunk in chunks:
            text = clean_space(" ".join(chunk["texts"]))
            tags = chunk_tags(chunk)

            if tags:
                text += " [REVIEW: " + " / ".join(tags) + "]"

            f.write(
                f"{chunk['start']:.2f} --> {chunk['end']:.2f} | "
                f"{chunk['speaker']} | {text}\n"
            )

    speakers = sorted(set(word["speaker"] for word in words))
    unknown_count = sum(1 for word in words if word["speaker"] == "UNKNOWN")

    with open(args.summary, "w", encoding="utf-8") as f:
        f.write("# Generic word-speaker alignment summary\n\n")
        f.write(f"- words: {len(words)}\n")
        f.write(f"- chunks: {len(chunks)}\n")
        f.write(f"- speakers: {len(speakers)}\n")
        f.write(f"- unknown_words: {unknown_count}\n\n")
        f.write("## Speakers\n\n")
        for spk in speakers:
            f.write(f"- {spk}\n")

    print("Saved chunks:", args.output_chunks)
    print("Saved words:", args.output_words)
    print("Saved summary:", args.summary)


if __name__ == "__main__":
    main()
