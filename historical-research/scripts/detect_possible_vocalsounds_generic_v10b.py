import argparse
import json
import re
from pathlib import Path

import numpy as np
import librosa


def parse_args():
    parser = argparse.ArgumentParser(
        description="Generic possible vocal sound detector for transcripts."
    )

    parser.add_argument("--audio", required=True, help="Input audio file")
    parser.add_argument("--words-json", required=True, help="Whisper word-level JSON")
    parser.add_argument("--transcript", required=True, help="Readable transcript with timestamps")

    parser.add_argument("--output", required=True, help="Output enhanced transcript")
    parser.add_argument("--candidates", required=True, help="Output candidate list")
    parser.add_argument("--summary", required=True, help="Output summary markdown")

    parser.add_argument("--energy-multiplier", type=float, default=2.2)
    parser.add_argument("--min-duration", type=float, default=0.25)
    parser.add_argument("--max-duration", type=float, default=3.0)
    parser.add_argument("--max-word-overlap-ratio", type=float, default=0.55)

    return parser.parse_args()


def load_words(path):
    with open(path, "r", encoding="utf-8") as f:
        result = json.load(f)

    words = []

    for seg in result.get("segments", []):
        for word in seg.get("words", []):
            start = word.get("start")
            end = word.get("end")
            text = word.get("word", "").strip()

            if start is None or end is None:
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
        "raw": line.strip(),
    }


def read_transcript(path):
    rows = []

    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            parsed = parse_transcript_line(line)

            if parsed:
                rows.append(parsed)

    return rows


def overlap(a_start, a_end, b_start, b_end):
    return max(0.0, min(a_end, b_end) - max(a_start, b_start))


def word_overlap_ratio(start, end, words):
    total = max(0.001, end - start)
    overlap_sum = 0.0

    for word in words:
        overlap_sum += overlap(start, end, word["start"], word["end"])

    return overlap_sum / total


def merge_active_frames(times, mask, hop_length_sec):
    candidates = []
    current_start = None
    current_end = None

    for t, active in zip(times, mask):
        t = float(t)

        if active and current_start is None:
            current_start = t
            current_end = t + hop_length_sec

        elif active:
            current_end = t + hop_length_sec

        elif not active and current_start is not None:
            candidates.append((current_start, current_end))
            current_start = None
            current_end = None

    if current_start is not None:
        candidates.append((current_start, current_end))

    return candidates


def merge_close_candidates(candidates, max_gap=0.20):
    if not candidates:
        return []

    candidates = sorted(candidates, key=lambda x: x[0])
    merged = [candidates[0]]

    for start, end in candidates[1:]:
        last_start, last_end = merged[-1]

        if start - last_end <= max_gap:
            merged[-1] = (last_start, max(last_end, end))
        else:
            merged.append((start, end))

    return merged


def classify_candidate(mean_zcr, mean_centroid, duration):
    """
    Heuristic only.
    This does not guarantee true laughter/cough classification.
    """

    if duration <= 1.2 and (mean_zcr > 0.14 or mean_centroid > 3500):
        return "POSSIBLE_COUGH_OR_NOISE"

    if 0.35 <= duration <= 2.8 and mean_zcr <= 0.14:
        return "POSSIBLE_LAUGHTER_OR_VOCAL_SOUND"

    return "POSSIBLE_VOCAL_SOUND"


def detect_candidates(audio_file, words, args):
    print("1. Loading audio...")
    y, sr = librosa.load(audio_file, sr=16000, mono=True)

    frame_length_sec = 0.25
    hop_length_sec = 0.10

    frame_length = int(frame_length_sec * sr)
    hop_length = int(hop_length_sec * sr)

    print("2. Computing audio features...")

    rms = librosa.feature.rms(
        y=y,
        frame_length=frame_length,
        hop_length=hop_length
    )[0]

    zcr = librosa.feature.zero_crossing_rate(
        y,
        frame_length=frame_length,
        hop_length=hop_length
    )[0]

    centroid = librosa.feature.spectral_centroid(
        y=y,
        sr=sr,
        n_fft=frame_length,
        hop_length=hop_length
    )[0]

    times = librosa.frames_to_time(
        np.arange(len(rms)),
        sr=sr,
        hop_length=hop_length
    )

    nonzero_rms = rms[rms > 1e-6]

    if len(nonzero_rms) == 0:
        median_energy = float(np.median(rms))
    else:
        median_energy = float(np.median(nonzero_rms))

    energy_threshold = median_energy * args.energy_multiplier

    print("Median energy:", median_energy)
    print("Energy threshold:", energy_threshold)

    high_energy = rms > energy_threshold
    raw_candidates = merge_active_frames(times, high_energy, hop_length_sec)
    raw_candidates = merge_close_candidates(raw_candidates)

    filtered = []

    for start, end in raw_candidates:
        duration = end - start

        if duration < args.min_duration:
            continue

        if duration > args.max_duration:
            continue

        ratio = word_overlap_ratio(start - 0.15, end + 0.15, words)

        # If this region is mostly covered by words, it is probably normal speech.
        # We keep only regions that are partly unexplained by Whisper words.
        if ratio > args.max_word_overlap_ratio:
            continue

        idx = np.where((times >= start) & (times <= end))[0]

        if len(idx) == 0:
            continue

        mean_rms = float(np.mean(rms[idx]))
        mean_zcr = float(np.mean(zcr[idx]))
        mean_centroid = float(np.mean(centroid[idx]))

        score = mean_rms / max(1e-8, median_energy)
        candidate_type = classify_candidate(mean_zcr, mean_centroid, duration)

        filtered.append({
            "start": start,
            "end": end,
            "duration": duration,
            "score": score,
            "type": candidate_type,
            "word_overlap_ratio": ratio,
            "mean_zcr": mean_zcr,
            "mean_centroid": mean_centroid,
        })

    return filtered


def add_candidates_to_transcript(transcript_rows, candidates):
    output_items = []
    inserted_candidate_ids = set()

    for row in transcript_rows:
        notes = []

        for i, cand in enumerate(candidates):
            ov = overlap(row["start"], row["end"], cand["start"], cand["end"])

            if ov > 0:
                notes.append(
                    f"{cand['start']:.2f}-{cand['end']:.2f} "
                    f"{cand['type']} score={cand['score']:.2f}"
                )
                inserted_candidate_ids.add(i)

        if notes:
            unique_notes = []
            for note in notes:
                if note not in unique_notes:
                    unique_notes.append(note)

            text = (
                row["raw"]
                + " [POSSIBLE_VOCAL_SOUND: "
                + " ; ".join(unique_notes)
                + " / CHECK_AUDIO]"
            )
        else:
            text = row["raw"]

        output_items.append({
            "start": row["start"],
            "line": text,
        })

    # Candidates that do not overlap any transcript segment:
    # insert as standalone audio event lines.
    for i, cand in enumerate(candidates):
        if i in inserted_candidate_ids:
            continue

        line = (
            f"{cand['start']:.2f} --> {cand['end']:.2f} | AUDIO_EVENT | "
            f"[{cand['type']} / CHECK_AUDIO / score={cand['score']:.2f}]"
        )

        output_items.append({
            "start": cand["start"],
            "line": line,
        })

    output_items = sorted(output_items, key=lambda x: x["start"])

    return [item["line"] for item in output_items]


def main():
    args = parse_args()

    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    Path(args.candidates).parent.mkdir(parents=True, exist_ok=True)
    Path(args.summary).parent.mkdir(parents=True, exist_ok=True)

    print("Loading Whisper words...")
    words = load_words(args.words_json)

    print("Loading transcript...")
    transcript_rows = read_transcript(args.transcript)

    candidates = detect_candidates(args.audio, words, args)

    print("Number of possible vocal sound candidates:", len(candidates))

    enhanced_lines = add_candidates_to_transcript(transcript_rows, candidates)

    with open(args.output, "w", encoding="utf-8") as f:
        for line in enhanced_lines:
            f.write(line + "\n")

    with open(args.candidates, "w", encoding="utf-8") as f:
        for cand in candidates:
            f.write(
                f"{cand['start']:.2f} --> {cand['end']:.2f} | "
                f"{cand['type']} | "
                f"score={cand['score']:.2f} | "
                f"word_overlap={cand['word_overlap_ratio']:.2f} | "
                f"zcr={cand['mean_zcr']:.3f} | "
                f"centroid={cand['mean_centroid']:.1f}\n"
            )

    summary = []
    summary.append("# Generic v10B — possible vocal sound detection")
    summary.append("")
    summary.append("This module detects candidate regions that may contain non-verbal vocal sounds.")
    summary.append("")
    summary.append("It does not guarantee that a region is truly laughter or cough.")
    summary.append("The output must be interpreted as candidates for human audio checking.")
    summary.append("")
    summary.append("## Parameters")
    summary.append("")
    summary.append(f"- audio: {args.audio}")
    summary.append(f"- words_json: {args.words_json}")
    summary.append(f"- transcript: {args.transcript}")
    summary.append(f"- energy_multiplier: {args.energy_multiplier}")
    summary.append(f"- max_word_overlap_ratio: {args.max_word_overlap_ratio}")
    summary.append("")
    summary.append("## Number of candidates")
    summary.append("")
    summary.append(str(len(candidates)))
    summary.append("")
    summary.append("## First candidates")
    summary.append("")

    for cand in candidates[:40]:
        summary.append(
            f"- {cand['start']:.2f} --> {cand['end']:.2f} | "
            f"{cand['type']} | score={cand['score']:.2f} | "
            f"word_overlap={cand['word_overlap_ratio']:.2f}"
        )

    summary.append("")
    summary.append("## Output files")
    summary.append("")
    summary.append(f"- enhanced transcript: {args.output}")
    summary.append(f"- candidates: {args.candidates}")

    with open(args.summary, "w", encoding="utf-8") as f:
        f.write("\n".join(summary))

    print("Saved enhanced transcript:", args.output)
    print("Saved candidates:", args.candidates)
    print("Saved summary:", args.summary)


if __name__ == "__main__":
    main()
