# Méthode

## Objectif

L'objectif est de produire une transcription diarisée, horodatée, lisible et traçable à partir d'un fichier audio.

## Étapes

### 1. Diarisation

La diarisation consiste à identifier qui parle et à quel moment.

Dans ce projet, cette étape repose sur pyannote.audio.

### 2. Transcription automatique

La transcription automatique consiste à transformer l'audio en texte.

Dans ce projet, cette étape repose sur Whisper.

### 3. Alignement mots-locuteurs

L'alignement consiste à associer les segments transcrits aux locuteurs détectés, en utilisant les horodatages.

### 4. Export

La dernière étape consiste à produire une sortie lisible contenant :

- les horodatages ;
- les labels de locuteurs ;
- le texte transcrit.

## Choix des outils

pyannote.audio et Whisper ont été utilisés car ils sont bien documentés, largement utilisés et adaptés à une intégration rapide dans une chaîne expérimentale.

D'autres outils existent, par exemple NVIDIA NeMo, SpeechBrain, Kaldi ou LIUM pour la diarisation, et wav2vec 2.0, Vosk, Google Speech-to-Text, Azure Speech ou Amazon Transcribe pour la transcription.
