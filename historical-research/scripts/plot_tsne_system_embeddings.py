import os
import re
import sys
from pathlib import Path
from collections import defaultdict

import numpy as np
import matplotlib.pyplot as plt
from sklearn.manifold import TSNE

from pyannote.audio import Model, Inference
from pyannote.core import Segment


AUDIO_FILE = "amicorpus/ES2008a/audio/ES2008a.Mix-Headset.wav"

MIN_DURATION = 1.0
MAX_DURATION = 10.0
MAX_SEGMENTS_PER_SPEAKER = 40


def read_system_diarization(path):
    segments_by_speaker = defaultdict(list)

    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()

            match = re.match(r"([0-9.]+)\s+-->\s+([0-9.]+)\s+(SPEAKER_\d+)", line)

            if not match:
                continue

            start = float(match.group(1))
            end = float(match.group(2))
            speaker = match.group(3)
            duration = end - start

            if duration < MIN_DURATION:
                continue

            if duration > MAX_DURATION:
                end = start + MAX_DURATION
                duration = MAX_DURATION

            segments_by_speaker[speaker].append((start, end, duration))

    selected_segments = []

    for speaker, segments in segments_by_speaker.items():
        segments = sorted(segments, key=lambda x: x[2], reverse=True)
        segments = segments[:MAX_SEGMENTS_PER_SPEAKER]

        for start, end, duration in segments:
            selected_segments.append((start, end, speaker))

    return selected_segments


def extract_embedding(inference, audio_file, start, end):
    segment = Segment(start, end)
    embedding = inference.crop(audio_file, segment)

    embedding = np.asarray(embedding).squeeze()

    if embedding.ndim > 1:
        embedding = embedding.mean(axis=0)

    return embedding


def plot_tsne(input_file, experiment_name):
    token = os.environ.get("HF_TOKEN")

    if token is None:
        raise RuntimeError("HF_TOKEN is not set. Run: export HF_TOKEN='your_token'")

    output_dir = Path("outputs/plots")
    output_dir.mkdir(parents=True, exist_ok=True)

    output_image = output_dir / f"tsne_{experiment_name}_system_labels.png"
    output_csv = output_dir / f"tsne_{experiment_name}_system_labels.csv"

    print("Reading system diarization:", input_file)
    segments = read_system_diarization(input_file)

    print(f"Number of selected segments: {len(segments)}")

    print("Loading pyannote embedding model...")
    model = Model.from_pretrained(
        "pyannote/embedding",
        use_auth_token=token
    )

    inference = Inference(model, window="whole")

    embeddings = []
    speakers = []
    times = []

    for i, (start, end, speaker) in enumerate(segments, start=1):
        print(f"[{i}/{len(segments)}] {speaker}: {start:.2f} --> {end:.2f}")

        try:
            emb = extract_embedding(inference, AUDIO_FILE, start, end)
            embeddings.append(emb)
            speakers.append(speaker)
            times.append((start, end))
        except Exception as e:
            print(f"Skipping segment {start:.2f}-{end:.2f}: {e}")

    X = np.vstack(embeddings)

    print("Running t-SNE...")

    perplexity = min(30, max(2, (len(X) - 1) // 3))

    tsne = TSNE(
        n_components=2,
        perplexity=perplexity,
        init="pca",
        learning_rate="auto",
        random_state=42
    )

    X_2d = tsne.fit_transform(X)

    unique_speakers = sorted(set(speakers))

    plt.figure(figsize=(10, 8))

    for speaker in unique_speakers:
        idx = [i for i, spk in enumerate(speakers) if spk == speaker]
        plt.scatter(
            X_2d[idx, 0],
            X_2d[idx, 1],
            label=speaker,
            alpha=0.75
        )

    plt.title(f"t-SNE visualization — {experiment_name} system labels")
    plt.xlabel("t-SNE dimension 1")
    plt.ylabel("t-SNE dimension 2")
    plt.legend()
    plt.tight_layout()
    plt.savefig(output_image, dpi=200)

    print("Saved image:", output_image)

    with open(output_csv, "w", encoding="utf-8") as f:
        f.write("speaker,start,end,x,y\n")

        for speaker, (start, end), point in zip(speakers, times, X_2d):
            f.write(
                f"{speaker},{start:.2f},{end:.2f},{point[0]:.6f},{point[1]:.6f}\n"
            )

    print("Saved CSV:", output_csv)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage:")
        print("python scripts/plot_tsne_system_embeddings.py <diarization_file> <experiment_name>")
        sys.exit(1)

    input_file = sys.argv[1]
    experiment_name = sys.argv[2]

    plot_tsne(input_file, experiment_name)
