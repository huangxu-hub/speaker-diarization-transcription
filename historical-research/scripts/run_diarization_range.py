import os
import torch
from pyannote.audio import Pipeline
from pyannote.audio.pipelines.utils.hook import ProgressHook
AUDIO_FILE = "audios/test1.wav"
HF_TOKEN = os.environ["HF_TOKEN"]

print("1. Loading pipeline...")

pipeline = Pipeline.from_pretrained(
    "pyannote/speaker-diarization-3.1", 
     use_auth_token=HF_TOKEN
)

if torch.cuda.is_available():
    print("2. Using GPU")
    pipeline.to(torch.device("cuda"))
else:
    print("2. Using CPU")

print("3. Running diarization...")

with ProgressHook() as hook:
    output = pipeline(
        AUDIO_FILE,
        min_speakers=1,
        max_speakers=3,
        hook=hook
    )

print("4. Saving output...")

with open("outputs/test2_diarization_range.txt", "w", encoding="utf-8") as f:

    for turn, _, speaker in output.itertracks(yield_label=True):

        line = f"{turn.start:.2f} --> {turn.end:.2f}  {speaker}"

        print(line)

        f.write(line + "\n")

print("Done.")
