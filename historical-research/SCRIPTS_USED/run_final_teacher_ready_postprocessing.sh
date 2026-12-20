#!/bin/bash
set -e
# Final teacher-ready post-processing/checks for the packaged deliverables.
# This does not rerun pyannote.audio or Whisper. It checks the final readable package.
python3 SCRIPTS_USED/final_teacher_ready_quality_checks.py
