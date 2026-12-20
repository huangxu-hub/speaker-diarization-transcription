# Scripts historiques retrouvés — diarisation et transcription

Archive de travail à examiner avant tout partage externe. Elle rassemble 17 scripts Python conservés en juin 2026 et deux scripts de vérification issus du paquet final V23. Ce n'est pas une copie intégrale du dépôt universitaire ni un pipeline autonome complet : certains scripts amont, données, versions de dépendances et sorties originales sont absents. Aucune nouvelle expérimentation ou performance n'est revendiquée.

## Contenu
- `scripts/` : expériences de diarisation, alignement, contrôles qualité, détection de chevauchements/pauses, représentation t-SNE et post-traitements.
- `SCRIPTS_USED/` : contrôles de qualité finaux du paquet V23. Le lanceur dépend de la structure historique des livrables non fournis.
- Aucun enregistrement audio, transcript interne, donnée d'entretien ou résultat individuel n'est inclus.

## Modifications nécessaires à la confidentialité
- build_annotated_transcript_for_correction.py: nom de corpus interne anonymisé dans un en-tête.
- run_diarization_num2.py: jeton Hugging Face remplacé par la variable d’environnement HF_TOKEN.
- run_diarization_range.py: jeton Hugging Face remplacé par la variable d’environnement HF_TOKEN.

Les autres fichiers de code sont conservés sans modification. Les scripts Python ont passé une vérification syntaxique ; les expériences audio n'ont pas été réexécutées. Les scripts peuvent dépendre de chemins, données et bibliothèques de l'environnement initial. Avant tout partage, confirmer l'autorisation de diffuser ces scripts avec l'encadrement du stage et vérifier les droits des contributeurs.

## Configuration
Les scripts nécessitant un accès Hugging Face utilisent la variable d'environnement HF_TOKEN. Ne jamais déposer un jeton réel dans Git. Les jetons présents dans les sauvegardes historiques doivent être révoqués s'ils sont encore actifs.
