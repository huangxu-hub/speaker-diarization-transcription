# Format de sortie

La sortie principale est une transcription annotée et lisible.

## Exemple TXT

```text
[00:00:01 - 00:00:05] SPEAKER_00: Bonjour, merci d'avoir accepté cet entretien.
[00:00:06 - 00:00:10] SPEAKER_01: Oui, merci à vous.
```

## Exemple JSON

```json
[
  {
    "start": 0.0,
    "end": 5.0,
    "speaker": "SPEAKER_00",
    "text": "Bonjour, merci d'avoir accepté cet entretien.",
    "annotation": "automatic_output_to_verify"
  }
]
```

## Champs

Chaque segment contient :

- `start` : début du segment ;
- `end` : fin du segment ;
- `speaker` : label automatique du locuteur ;
- `text` : texte transcrit automatiquement ;
- `annotation` : information indiquant que la sortie automatique doit être vérifiée.

## Remarque

Les labels comme `SPEAKER_00` ou `SPEAKER_01` ne correspondent pas à une identité réelle.

Ils permettent seulement de distinguer les locuteurs détectés automatiquement.
