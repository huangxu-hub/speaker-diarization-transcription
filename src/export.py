"""
Export module.

This module exports aligned transcription results
into readable TXT and structured JSON formats.
"""

from pathlib import Path
import json


def format_time(seconds):
    """Convert seconds to HH:MM:SS format."""
    seconds = int(seconds)
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def export_readable_transcript(aligned_segments, output_path: Path):
    """Export aligned segments into a readable transcript."""
    with open(output_path, "w", encoding="utf-8") as f:
        for segment in aligned_segments:
            start = format_time(segment["start"])
            end = format_time(segment["end"])
            speaker = segment["speaker"]
            text = segment["text"]
            annotation = segment.get("annotation", "")
            f.write(f"[{start} - {end}] {speaker}: {text}\n")
            if annotation:
                f.write(f"    Annotation: {annotation}\n")


def export_json_transcript(aligned_segments, output_path: Path):
    """Export aligned segments into a structured JSON file."""
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(aligned_segments, f, ensure_ascii=False, indent=2)
