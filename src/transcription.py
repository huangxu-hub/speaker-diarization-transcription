"""
Transcription module.

This module transforms speech into text.
In the full project, this step can use Whisper.

Current demonstration:
    The demo mode returns example transcription segments so the complete pipeline
    can be tested without publishing private audio data.
"""

from pathlib import Path


def run_transcription(audio_path: Path, demo: bool = False):
    """
    Run automatic speech recognition on an audio file.

    Parameters
    ----------
    audio_path : Path
        Path to the input audio file.
    demo : bool
        If True, return demonstration segments.

    Returns
    -------
    list
        A list of transcribed segments.
    """

    if demo:
        return [
            {"start": 0.0, "end": 5.0, "text": "Bonjour, merci d'avoir accepté cet entretien."},
            {"start": 5.0, "end": 10.0, "text": "Oui, merci à vous."},
            {"start": 10.0, "end": 14.0, "text": "Nous allons maintenant parler du projet."},
        ]

    # ---------------------------------------------------------------------
    # TODO: replace this placeholder with the real Whisper transcription.
    #
    # Example structure:
    # import whisper
    # model = whisper.load_model("base")
    # result = model.transcribe(str(audio_path), language="fr")
    #
    # transcription_segments = []
    # for segment in result["segments"]:
    #     transcription_segments.append({
    #         "start": float(segment["start"]),
    #         "end": float(segment["end"]),
    #         "text": segment["text"].strip()
    #     })
    #
    # return transcription_segments
    # ---------------------------------------------------------------------

    raise NotImplementedError(
        "Real transcription is not implemented in this clean demo version. "
        "Use --demo, or insert the Whisper code used during the internship."
    )
