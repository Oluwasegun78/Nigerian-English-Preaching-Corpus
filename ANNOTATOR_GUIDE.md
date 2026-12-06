# Research assistant: transcript correction

Choose one format: TXT (any plain-text editor) or ELAN. Keep the audio and worksheet together. Save an edited copy as `correction_reviewed.txt` or `correction_reviewed.eaf`. In TextEdit use plain text and turn off smart quotes. Do not change IDs or timestamps. Return the edited file, your assigned ID and minutes spent to the coordinator. Do not distribute the recording or transcript.

Listen to every unit, including blank ones. For regular correction, the `CORRECTED` field starts with the ASR prediction; edit it to match the audio exactly. For the blind reference, it starts empty; transcribe independently and do not consult ASR. Preserve spoken grammar, repetitions, false starts, fillers, repairs, and code-switching. Do not standardize Nigerian English or replace spoken scripture with written Bible passages. Use `[unclear]` for unintelligible speech; never guess. Listen across unit boundaries; place each word once, in the unit where it starts. Flag suspected timestamp errors in NOTES. If a unit contains multiple speakers/languages, mark MIXED and explain; supervisor will resolve boundaries. Identify the target voice using the coordinator's verified speaker reference, not a name in the transcript.

| Field (TXT / ELAN) | Allowed values / instruction |
|---|---|
| CORRECTED / Corrected_Transcript | Actual audible words; one line per TXT unit. Empty only for non-speech with explanatory note. |
| SPEAKER / Speaker_ID | TARGET, OTHER, MIXED, NONE, UNKNOWN |
| LANGUAGE / Language | EN, YO, OTHER, MIXED, NONE, UNKNOWN |
| STATUS / Correction_Status | REVIEWED only after listening; otherwise PENDING |
| INCLUDE_MFA / Include_MFA | YES only for clear target-speaker English without unresolved uncertainty; otherwise NO. This does not authorize alignment. |
| NOTES / Notes | Explain silence, music, overlap, mixed speech, uncertainty, boundary problems; use `-` when no notes. |

For the blind benchmark, transcribe all audible speech; the MFA field does not determine which words count in WER. The coordinator must resolve uncertainty and verify all words before scoring. If an ELAN child annotation is absent, use the corresponding symbolic association under the existing Unit_ID, or choose TXT instead. Never create new time slots in a correction worksheet.
