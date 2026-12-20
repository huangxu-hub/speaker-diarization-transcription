import argparse
import csv
import json
import re
from pathlib import Path
from collections import Counter


FILLERS = {
    "euh", "hum", "ben", "bah", "hein", "quoi", "voilà", "alors", "ouais"
}


def parse_args():
    parser = argparse.ArgumentParser(description="Build readable annotated transcript for correction.")
    parser.add_argument("--chunk-transcript", required=True)
    parser.add_argument("--word-speakers-json", required=True)
    parser.add_argument("--audio-event-classification-csv", required=True)
    parser.add_argument("--pause-hesitation-candidates", required=True)
    parser.add_argument("--speech-overlap-candidates", required=True)
    parser.add_argument("--output-md", required=True)
    return parser.parse_args()


def fmt_time(seconds):
    seconds = float(seconds)
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:05.2f}"


def normalize_word(w):
    w = w.lower().strip()
    w = re.sub(r"^[^\wàâçéèêëîïôûùüÿñæœ]+", "", w)
    w = re.sub(r"[^\wàâçéèêëîïôûùüÿñæœ]+$", "", w)
    return w


def clean_text(text):
    text = re.sub(r"\[REVIEW:[^\]]+\]", "", text)
    text = re.sub(r"\[(CHECK_[^\]]+|SHORT_SEGMENT|QUESTION_TURN|LOW_[^\]]+)[^\]]*\]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def overlap(a_start, a_end, b_start, b_end):
    return max(0.0, min(a_end, b_end) - max(a_start, b_start))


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
        "start": start,
        "end": end,
        "speaker": speaker,
        "text": text,
    }


def parse_candidate_file(path, category):
    records = []
    p = Path(path)

    if not p.exists():
        return records

    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()

            if not line:
                continue

            m = re.match(
                r"^(\d+(?:\.\d+)?)\s*-->\s*(\d+(?:\.\d+)?)\s*\|\s*(\[[^\]]+\])\s*\|\s*(.*)$",
                line,
            )

            if not m:
                continue

            records.append({
                "start": float(m.group(1)),
                "end": float(m.group(2)),
                "category": category,
                "label": m.group(3).strip(),
                "details": m.group(4).strip(),
            })

    return records


def status_fr(status):
    status = status or ""
    if "forte" in status:
        return "forte confiance"
    if "moyenne" in status:
        return "confiance moyenne"
    if "faible" in status:
        return "faible confiance"
    return "incertain"


def audio_event_label(row):
    event = row.get("predicted_event", "")
    score = float(row.get("target_score", 0.0))
    status = status_fr(row.get("status", ""))
    speech_overlap = str(row.get("speech_overlap", "")).lower() in {"true", "1", "yes", "oui"}

    if event == "rire":
        label = "possible rire"
    elif event == "toux":
        label = "possible toux"
    elif event == "applaudissement":
        label = "possible applaudissement"
    elif event == "respiration":
        label = "possible respiration"
    else:
        label = "événement audio incertain"

    overlap_txt = " + chevauchement parole possible" if speech_overlap else ""

    return f"{label} / score={score:.3f} / {status}{overlap_txt} / à vérifier"


def load_audio_events(path):
    records = []

    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)

        for row in reader:
            records.append({
                "start": float(row["start"]),
                "end": float(row["end"]),
                "category": "AUDIO_EVENT",
                "label": audio_event_label(row),
                "details": f"clip={row.get('clip_name', '')}",
            })

    return records


def load_speech(path):
    records = []
    speaker_map = {}
    next_id = 1

    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            rec = parse_speech_line(line)

            if rec is None:
                continue

            original = rec["speaker"]

            if original not in speaker_map:
                speaker_map[original] = f"L{next_id}"
                next_id += 1

            rec["original_speaker"] = original
            rec["speaker"] = speaker_map[original]
            records.append(rec)

    return records, speaker_map


def load_fillers(word_json_path, speaker_map):
    words = json.loads(Path(word_json_path).read_text(encoding="utf-8"))

    records = []

    for w in words:
        text = normalize_word(w.get("text", ""))

        if text in FILLERS:
            original_speaker = w.get("speaker", "UNKNOWN")
            speaker = speaker_map.get(original_speaker, original_speaker)

            records.append({
                "start": float(w["start"]),
                "end": float(w["end"]),
                "category": "MARQUEUR_ORAL",
                "label": text,
                "details": f"speaker={speaker}",
            })

    return records


def attach_annotations_to_speech(speech_records, annotations):
    result = []

    for speech in speech_records:
        attached = []

        for ann in annotations:
            ov = overlap(speech["start"], speech["end"], ann["start"], ann["end"])

            # Attach if annotation overlaps speech or is very close to it
            close = (
                abs(ann["start"] - speech["end"]) <= 0.8
                or abs(ann["end"] - speech["start"]) <= 0.8
            )

            if ov > 0 or close:
                attached.append(ann)

        attached.sort(key=lambda x: (x["start"], x["category"]))
        result.append((speech, attached))

    return result


def main():
    args = parse_args()

    Path(args.output_md).parent.mkdir(parents=True, exist_ok=True)

    speech_records, speaker_map = load_speech(args.chunk_transcript)

    fillers = load_fillers(args.word_speakers_json, speaker_map)
    audio_events = load_audio_events(args.audio_event_classification_csv)
    pause_events = parse_candidate_file(args.pause_hesitation_candidates, "PAUSE_HESITATION")
    overlap_events = parse_candidate_file(args.speech_overlap_candidates, "SPEECH_OVERLAP")

    annotations = []
    annotations.extend(fillers)
    annotations.extend(audio_events)
    annotations.extend(pause_events)
    annotations.extend(overlap_events)

    attached = attach_annotations_to_speech(speech_records, annotations)

    counts = Counter(ann["category"] for ann in annotations)

    with open(args.output_md, "w", encoding="utf-8") as f:
        f.write("# Annotated Transcript for Correction — Échantillon audio (5 min)\n\n")

        f.write("## Objectif\n\n")
        f.write(
            "Ce fichier présente la transcription segment par segment. "
            "Sous chaque segment, les éléments détectés autour de ce passage sont listés : "
            "marqueurs oraux, événements audio, pauses/hésitations et chevauchements de parole.\n\n"
        )

        f.write(
            "Tous les éléments sont des candidats à vérifier. "
            "La décision finale appartient à l'étape de correction / enrichissement.\n\n"
        )

        f.write("## Résumé\n\n")
        f.write(f"- segments de parole : {len(speech_records)}\n")
        for key, value in counts.items():
            f.write(f"- {key}: {value}\n")
        f.write("\n")

        f.write("## Speaker mapping\n\n")
        for original, mapped in speaker_map.items():
            f.write(f"- {original} -> {mapped}\n")
        f.write("\n")

        f.write("## Transcription annotée\n\n")

        for speech, anns in attached:
            f.write(
                f"### {fmt_time(speech['start'])} --> {fmt_time(speech['end'])} | {speech['speaker']}\n\n"
            )
            f.write(f"{speech['text']}\n\n")

            if anns:
                f.write("**Annotations à vérifier :**\n\n")

                for ann in anns:
                    f.write(
                        f"- {fmt_time(ann['start'])} --> {fmt_time(ann['end'])} "
                        f"| {ann['category']} | {ann['label']}"
                    )

                    if ann["details"]:
                        f.write(f" | {ann['details']}")

                    f.write("\n")

                f.write("\n")
            else:
                f.write("_Aucune annotation détectée autour de ce segment._\n\n")

        f.write("## Note\n\n")
        f.write(
            "Ce fichier est destiné à faciliter la correction : il ne remplace pas le fichier master, "
            "mais il rend les annotations plus lisibles dans le contexte de chaque prise de parole.\n"
        )

    print("Saved:", args.output_md)


if __name__ == "__main__":
    main()
