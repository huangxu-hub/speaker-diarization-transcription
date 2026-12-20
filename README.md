# Diarisation et transcription automatique - Xu Huang

## 1. Objectif du projet

Ce dépôt présente une version de démonstration de la chaîne de traitement développée pendant mon stage de M1 à l’Université de Tours, et des scripts historiques retrouvés lors de la préparation de mon portfolio.

L'objectif est de transformer un fichier audio en une transcription annotée contenant :

- le texte transcrit automatiquement ;
- les locuteurs détectés automatiquement ;
- les horodatages ;
- une sortie lisible et exploitable pour une vérification humaine.

Cette chaîne correspond à la première étape du projet : préparer un fichier annoté/enrichi qui pourra ensuite être utilisé par un outil de correction ou d'enrichissement.

## Code de recherche retrouvé

Le dossier [historical-research/](historical-research/) contient 18 scripts Python et un lanceur shell provenant des sauvegardes de juin 2026 et du paquet final V23 : diarisation, alignement, contrôles qualité, chevauchements, pauses, visualisation t-SNE et post-traitements. Le [README de récupération](historical-research/README.md) indique la provenance, les modifications de confidentialité et les limites. Il ne s'agit pas d'une copie intégrale du dépôt universitaire d'origine.

Le code de démonstration à la racine reste distinct de ces scripts historiques. Le dépôt ne contient pas les entretiens internes ni les jetons d'accès. Le travail de correction/enrichissement LLM était une phase collaborative distincte : le code original fourni par Zhihao Guo se trouve dans le dépôt [Phase 2 — LLM transcript post-correction](https://github.com/huangxu-hub/llm-transcript-postcorrection), avec une démonstration synthétique et des tests hors ligne. Cette phase n'est pas présentée comme un développement individuel.

## 2. Fonctionnement général

La chaîne suit les étapes suivantes :

```text
fichier audio
→ diarisation avec pyannote.audio
→ transcription avec Whisper
→ alignement entre les mots et les locuteurs
→ export d'une transcription lisible
```

## 3. Installation

Cloner le dépôt :

```bash
git clone https://github.com/huangxu-hub/speaker-diarization-transcription.git
cd speaker-diarization-transcription
```

Créer un environnement virtuel :

```bash
python -m venv .venv
source .venv/bin/activate
```

Installer les dépendances :

```bash
pip install -r requirements.txt
```

## 4. Configuration

Certaines méthodes peuvent nécessiter un token Hugging Face.

Pour des raisons de sécurité, les tokens ne sont pas inclus dans ce dépôt.

Un exemple de configuration est fourni dans :

```text
config.example.json
```

Il faut créer localement un fichier `config.json` ou un fichier `.env` contenant les informations nécessaires.

## 5. Utilisation

### Mode démonstration sans données privées

```bash
python run_pipeline.py --demo --output outputs/example_transcript.txt --json outputs/example_transcript.json
```

### Traitement audio réel

Le lanceur de démonstration `run_pipeline.py` exécute uniquement le mode `--demo` avec des segments fictifs ; ses modules de diarisation et de transcription contiennent des points d'intégration pour les modèles réels. Les scripts historiques de traitement audio sont disponibles séparément dans [historical-research/](historical-research/). Ils ne sont pas un pipeline autonome entièrement reproductible sans les ressources et dépendances originales.

Les fichiers audio réels et les données internes ne sont pas inclus dans le dépôt pour des raisons de confidentialité.

## 6. Format de sortie

La sortie lisible suit le format suivant :

```text
[00:00:01 - 00:00:05] SPEAKER_00: Bonjour...
[00:00:06 - 00:00:10] SPEAKER_01: Oui, alors...
```

Chaque ligne contient :

- un horodatage de début ;
- un horodatage de fin ;
- un label de locuteur ;
- le texte transcrit.

## 7. Contenu du dépôt

```text
src/
    modules Python pour la diarisation, la transcription, l'alignement et l'export

docs/
    documentation sur la méthode, le format de sortie, les limites et les retours utilisateur

examples/
    exemples de sortie

outputs/
    dossier local pour les sorties générées
```

## 8. Limites

Les résultats sont automatiques et peuvent contenir des erreurs, en particulier dans les cas suivants :

- bruit de fond ;
- chevauchements de parole ;
- tours de parole très courts ;
- voix proches ;
- passages incertains ou mal transcrits.

La validation humaine reste nécessaire.

## 9. Perspectives

Les perspectives principales sont :

- annoter un petit corpus interne pour une évaluation plus précise ;
- obtenir un retour utilisateur sur les données réelles ;
- comparer la chaîne avec d'autres outils de diarisation ou de transcription ;
- connecter cette sortie à un outil de correction ou d'enrichissement par LLM.
