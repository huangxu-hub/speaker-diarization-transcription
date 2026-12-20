"""
Alignment module.

This module associates transcribed text with speaker labels
using timestamps from diarization and transcription.
"""


def align_words_with_speakers(diarization_segments, transcription_segments):
    """
    Align transcription segments with diarization speaker labels.

    The method used here is simple and transparent:
    for each transcription segment, we select the diarization speaker
    with the largest time overlap.

    Parameters
    ----------
    diarization_segments : list
        Output of the diarization module.
    transcription_segments : list
        Output of the transcription module.

    Returns
    -------
    list
        Aligned segments containing start, end, speaker and text.
    """

    aligned_segments = []

    for transcription in transcription_segments:
        t_start = transcription["start"]
        t_end = transcription["end"]

        best_speaker = "UNKNOWN"
        best_overlap = 0.0

        for diarization in diarization_segments:
            d_start = diarization["start"]
            d_end = diarization["end"]

            overlap_start = max(t_start, d_start)
            overlap_end = min(t_end, d_end)
            overlap = max(0.0, overlap_end - overlap_start)

            if overlap > best_overlap:
                best_overlap = overlap
                best_speaker = diarization["speaker"]

        aligned_segments.append({
            "start": t_start,
            "end": t_end,
            "speaker": best_speaker,
            "text": transcription["text"],
            "annotation": "automatic_output_to_verify"
        })

    return aligned_segments
