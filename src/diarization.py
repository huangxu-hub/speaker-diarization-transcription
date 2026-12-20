"""
Diarization module.

This module identifies who speaks and when in the audio file.
In the full project, this step can use pyannote.audio.

Current demonstration:
    The demo mode returns example segments so the complete pipeline can be tested
    without publishing private audio data.
"""

from pathlib import Path


def run_diarization(audio_path: Path, demo: bool = False):
    """
    Run speaker diarization on an audio file.

    Parameters
    ----------
    audio_path : Path
        Path to the input audio file.
    demo : bool
        If True, return demonstration segments.

    Returns
    -------
    list
        A list of diarization segments.
    """

    if demo:
        return [
            {"start": 0.0, "end": 5.0, "speaker": "SPEAKER_00"},
            {"start": 5.0, "end": 10.0, "speaker": "SPEAKER_01"},
            {"start": 10.0, "end": 14.0, "speaker": "SPEAKER_00"},
        ]

    # ---------------------------------------------------------------------
    # TODO: replace this placeholder with the real pyannote.audio pipeline.
    #
    # Example structure:
    # from pyannote.audio import Pipeline
    # import os
    #
    # token = os.getenv("HUGGINGFACE_TOKEN")
    # pipeline = Pipeline.from_pretrained(
    #     "pyannote/speaker-diarization-3.1",
    #     use_auth_token=token
    # )
    # diarization = pipeline(str(audio_path))
    #
    # diarization_segments = []
    # for turn, _, speaker in diarization.itertracks(yield_label=True):
    #     diarization_segments.append({
    #         "start": float(turn.start),
    #         "end": float(turn.end),
    #         "speaker": speaker
    #     })
    #
    # return diarization_segments
    # ---------------------------------------------------------------------

    raise NotImplementedError(
        "Real diarization is not implemented in this clean demo version. "
        "Use --demo, or insert the pyannote.audio code used during the internship."
    )
