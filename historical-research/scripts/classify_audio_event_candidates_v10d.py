import argparse
import csv
import re
import subprocess
from pathlib import Path
from collections import Counter

import torch
import librosa
from transformers import AutoFeatureExtractor, AutoModelForAudioClassification


DEFAULT_MODEL = "MIT/ast-finetuned-audioset-10-10-0.4593"


EVENT_KEYWORDS = {
    "rire": [
        "laughter",
        "laugh",
        "giggle",
        "snicker",
        "chuckle",
        "chortle",
    ],
    "toux": [
        "cough",
        "throat clearing",
        "clearing throat",
    ],
    "applaudissement": [
        "applause",
        "clapping",
        "clap",
    ],
    "respiration": [
        "breathing",
        "sigh",
        "sniff",
        "wheeze",
    ],
}

GENERIC_SPEECH_KEYWORDS = [
    "speech",
    "conversation",
    "male speech",
    "female speech",
    "man speaking",
    "woman speaking",
    "narration",
    "inside, small room",
]


def parse_args():
    parser = argparse.ArgumentParser(
        description="Classify audio event candidates v10D, ignoring generic speech dominance."
    )
    parser.add_argument("--audio", required=True)
    parser.add_argument("--candidates", required=True)
    parser.add_argument("--output-csv", required=True)
    parser.add_argument("--output-md", required=True)
    parser.add_argument("--clips-dir", required=True)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--padding", type=float, default=0.5)
    parser.add_argument("--top-k", type=int, default=15)
    parser.add_argument("--min-target-score", type=float, default=0.08)
    return parser.parse_args()


def fmt_time(seconds):
    seconds = float(seconds)
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:05.2f}"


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

    return {
        "start": float(m.group(1)),
        "end": float(m.group(2)),
        "raw_label": m.group(3).strip(),
        "raw_line": line,
    }


def cut_clip(audio, start, end, output_path):
    start = max(0.0, start)
    duration = max(0.2, end - start)

    cmd = [
        "ffmpeg",
        "-y",
        "-ss",
        f"{start:.3f}",
        "-i",
        audio,
        "-t",
        f"{duration:.3f}",
        "-ac",
        "1",
        "-ar",
        "16000",
        str(output_path),
    ]

    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def classify_clip(clip_path, extractor, model, id2label, top_k):
    audio, sr = librosa.load(str(clip_path), sr=16000, mono=True)

    inputs = extractor(
        audio,
        sampling_rate=16000,
        return_tensors="pt",
        padding=True,
    )

    with torch.no_grad():
        logits = model(**inputs).logits
        probs = torch.sigmoid(logits)[0]

    values, indices = torch.topk(probs, k=min(top_k, probs.shape[0]))

    results = []

    for value, idx in zip(values.tolist(), indices.tolist()):
        label = id2label[idx]
        results.append({
            "label": label,
            "label_lower": label.lower(),
            "score": float(value),
        })

    return results


def contains_any(label_lower, keywords):
    return any(kw in label_lower for kw in keywords)


def compute_event_scores(results):
    event_scores = {}
    event_evidence = {}

    for event_name, keywords in EVENT_KEYWORDS.items():
        matched = []

        for r in results:
            if contains_any(r["label_lower"], keywords):
                matched.append(r)

        if matched:
            score_sum = sum(r["score"] for r in matched)
            score_max = max(r["score"] for r in matched)
            evidence = "; ".join(f"{r['label']}={r['score']:.3f}" for r in matched)
        else:
            score_sum = 0.0
            score_max = 0.0
            evidence = ""

        event_scores[event_name] = {
            "sum": score_sum,
            "max": score_max,
        }
        event_evidence[event_name] = evidence

    speech_score = 0.0
    speech_evidence = []

    for r in results:
        if contains_any(r["label_lower"], GENERIC_SPEECH_KEYWORDS):
            speech_score = max(speech_score, r["score"])
            speech_evidence.append(f"{r['label']}={r['score']:.3f}")

    return event_scores, event_evidence, speech_score, "; ".join(speech_evidence)


def choose_event(event_scores, event_evidence, min_target_score):
    best_event = None
    best_score = 0.0

    for event_name, scores in event_scores.items():
        score = scores["sum"]

        if score > best_score:
            best_score = score
            best_event = event_name

    if best_event is None or best_score < min_target_score:
        return "événement_audio_incertain", best_score, ""

    return best_event, best_score, event_evidence.get(best_event, "")


def confidence_label(score):
    if score >= 0.30:
        return "forte_confiance_à_vérifier"
    if score >= 0.15:
        return "confiance_moyenne_à_vérifier"
    if score >= 0.08:
        return "faible_confiance_à_vérifier"
    return "incertain_à_vérifier"


def main():
    args = parse_args()

    Path(args.output_csv).parent.mkdir(parents=True, exist_ok=True)
    Path(args.output_md).parent.mkdir(parents=True, exist_ok=True)
    clips_dir = Path(args.clips_dir)
    clips_dir.mkdir(parents=True, exist_ok=True)

    print("Loading audio classifier:", args.model)
    extractor = AutoFeatureExtractor.from_pretrained(args.model)
    model = AutoModelForAudioClassification.from_pretrained(args.model)
    model.eval()

    id2label = model.config.id2label

    candidates = []
    with open(args.candidates, "r", encoding="utf-8") as f:
        for line in f:
            cand = parse_candidate_line(line)
            if cand:
                candidates.append(cand)

    rows = []
    counts = Counter()

    for idx, cand in enumerate(candidates, start=1):
        padded_start = max(0.0, cand["start"] - args.padding)
        padded_end = cand["end"] + args.padding

        clip_name = f"event_{idx:03d}_{cand['start']:.2f}_{cand['end']:.2f}.wav"
        clip_path = clips_dir / clip_name

        cut_clip(args.audio, padded_start, padded_end, clip_path)

        results = classify_clip(
            clip_path,
            extractor,
            model,
            id2label,
            args.top_k,
        )

        event_scores, event_evidence, speech_score, speech_evidence = compute_event_scores(results)

        predicted_event, target_score, evidence = choose_event(
            event_scores,
            event_evidence,
            args.min_target_score,
        )

        status = confidence_label(target_score)

        speech_overlap = speech_score >= 0.30

        counts[predicted_event] += 1
        counts[status] += 1

        top_labels = "; ".join(
            [f"{r['label']}={r['score']:.3f}" for r in results[:8]]
        )

        rows.append({
            "id": idx,
            "start": cand["start"],
            "end": cand["end"],
            "start_fmt": fmt_time(cand["start"]),
            "end_fmt": fmt_time(cand["end"]),
            "raw_candidate": cand["raw_label"],
            "predicted_event": predicted_event,
            "target_score": target_score,
            "status": status,
            "speech_overlap": speech_overlap,
            "speech_score": speech_score,
            "event_evidence": evidence,
            "speech_evidence": speech_evidence,
            "clip_name": clip_name,
            "top_labels": top_labels,
            "raw_line": cand["raw_line"],
        })

    with open(args.output_csv, "w", encoding="utf-8", newline="") as f:
        fieldnames = [
            "id",
            "start",
            "end",
            "start_fmt",
            "end_fmt",
            "raw_candidate",
            "predicted_event",
            "target_score",
            "status",
            "speech_overlap",
            "speech_score",
            "event_evidence",
            "speech_evidence",
            "clip_name",
            "top_labels",
            "raw_line",
        ]

        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    with open(args.output_md, "w", encoding="utf-8") as f:
        f.write("# Classification des événements audio — v10D\n\n")

        f.write("## Objectif\n\n")
        f.write(
            "Ce module améliore la classification des événements audio en évitant que les labels génériques "
            "comme Speech dominent la décision finale. Speech est conservé comme indication de chevauchement "
            "avec la parole, mais la catégorie finale privilégie les événements non verbaux comme rire, toux, "
            "applaudissement ou respiration.\n\n"
        )

        f.write("Les événements restent des candidats à vérifier, et non des annotations définitives.\n\n")

        f.write("## Résumé\n\n")
        f.write(f"- nombre de candidats : {len(rows)}\n")
        for key, value in counts.items():
            f.write(f"- {key} : {value}\n")

        f.write("\n## Candidats classifiés\n\n")
        f.write("| ID | Temps | Événement prédit | Score cible | Statut | Chevauchement parole | Clip | Contrôle automatique |\n")
        f.write("|---|---|---|---:|---|---|---|---|\n")

        for row in rows:
            f.write(
                f"| {row['id']} "
                f"| {row['start_fmt']} --> {row['end_fmt']} "
                f"| {row['predicted_event']} "
                f"| {row['target_score']:.3f} "
                f"| {row['status']} "
                f"| {row['speech_overlap']} "
                f"| `{row['clip_name']}` "
                f"| à vérifier |\n"
            )

        f.write("\n## Détails\n\n")

        for row in rows:
            f.write(f"### Event {row['id']} — {row['start_fmt']} --> {row['end_fmt']}\n\n")
            f.write(f"- événement prédit : {row['predicted_event']}\n")
            f.write(f"- score cible : {row['target_score']:.3f}\n")
            f.write(f"- statut : {row['status']}\n")
            f.write(f"- chevauchement parole : {row['speech_overlap']} ")
            f.write(f"(speech_score={row['speech_score']:.3f})\n")
            f.write(f"- indices événement : {row['event_evidence']}\n")
            f.write(f"- indices parole : {row['speech_evidence']}\n")
            f.write(f"- top labels : {row['top_labels']}\n")
            f.write(f"- clip : `{row['clip_name']}`\n\n")

        f.write("## Remarque méthodologique\n\n")
        f.write(
            "La classification automatique fournit une hypothèse plus précise, mais les segments peuvent contenir "
            "de la parole superposée ou du bruit. La validation finale reste donc nécessaire dans l'étape de "
            "correction / enrichissement.\n"
        )

    print("Saved CSV:", args.output_csv)
    print("Saved MD:", args.output_md)
    print("Saved clips:", clips_dir)


if __name__ == "__main__":
    main()
