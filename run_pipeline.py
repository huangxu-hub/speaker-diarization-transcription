"""
Main script for the diarization and transcription pipeline.

Goal:
    Receive an audio file and produce an annotated transcription
    with speaker labels, timestamps and transcribed text.

This version is a clean demonstration structure for the end of the internship.
It includes a --demo mode so that the workflow can be tested without private audio data.
"""

import argparse
from pathlib import Path

from src.diarization import run_diarization
from src.transcription import run_transcription
from src.alignment import align_words_with_speakers
from src.export import export_readable_transcript, export_json_transcript


def main():
    parser = argparse.ArgumentParser(
        description="Run diarization + transcription pipeline on an audio file."
    )

    parser.add_argument(
        "--audio",
        required=False,
        help="Path to the input audio file. Required unless --demo is used."
    )

    parser.add_argument(
        "--output",
        required=True,
        help="Path to the output transcript file, for example outputs/example_transcript.txt."
    )

    parser.add_argument(
        "--json",
        required=False,
        help="Optional JSON output path, for example outputs/example_transcript.json."
    )

    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run a demonstration without private audio data."
    )

    args = parser.parse_args()

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if args.demo:
        audio_path = Path("DEMO_AUDIO")
        print("Demo mode enabled: no private audio file is required.")
    else:
        if args.audio is None:
            raise ValueError("Please provide --audio data/example.wav or use --demo.")
        audio_path = Path(args.audio)
        if not audio_path.exists():
            raise FileNotFoundError(f"Audio file not found: {audio_path}")

    print("Step 1/4 - Diarization...")
    diarization_result = run_diarization(audio_path, demo=args.demo)

    print("Step 2/4 - Transcription...")
    transcription_result = run_transcription(audio_path, demo=args.demo)

    print("Step 3/4 - Alignment words-speakers...")
    aligned_segments = align_words_with_speakers(
        diarization_result,
        transcription_result
    )

    print("Step 4/4 - Export readable transcript...")
    export_readable_transcript(aligned_segments, output_path)

    if args.json:
        export_json_transcript(aligned_segments, Path(args.json))

    print(f"Done. Output written to: {output_path}")
    if args.json:
        print(f"JSON output written to: {args.json}")


if __name__ == "__main__":
    main()
