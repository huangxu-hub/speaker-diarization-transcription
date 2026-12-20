def read_diarization(path):
    diarization = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if "-->" not in line:
                continue
            time_part, speaker = line.strip().rsplit("  ", 1)
            start, end = time_part.split(" --> ")
            diarization.append((float(start), float(end), speaker))
    return diarization


def read_transcript(path):
    transcript = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if "-->" not in line or "|" not in line:
                continue
            time_part, text = line.strip().split("|", 1)
            start, end = time_part.split(" --> ")
            transcript.append((float(start), float(end), text.strip()))
    return transcript


def find_best_speaker(seg_start, seg_end, diarization):
    best_speaker = "UNKNOWN"
    best_overlap = 0.0

    for dia_start, dia_end, speaker in diarization:
        overlap_start = max(seg_start, dia_start)
        overlap_end = min(seg_end, dia_end)
        overlap = max(0.0, overlap_end - overlap_start)

        if overlap > best_overlap:
            best_overlap = overlap
            best_speaker = speaker

    return best_speaker


diarization = read_diarization("outputs/test2_diarization.txt")
transcript = read_transcript("outputs/test2_transcript.txt")

with open("outputs/test2_final_transcript.txt", "w", encoding="utf-8") as f:
    for start, end, text in transcript:
        speaker = find_best_speaker(start, end, diarization)
        line = f"{start:.2f} --> {end:.2f} | {speaker} | {text}"
        print(line)
        f.write(line + "\n")
