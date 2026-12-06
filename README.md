# Nigerian English Preaching Corpus (NEPC)

**Development snapshot — 6 December 2026; v0.1.1-alpha development checkpoint. Not a released corpus.**

NEPC is a developing research resource for Nigerian English sociophonetics, discourse, pragmatics and speech technology. The initial study asks whether preaching topic is associated with within-preacher vowel-space compression or expansion. The planned balanced subset comprises three interpersonal-love and three eschatological sermons per preacher (Kumuyi, Adeboye, Oyedepo, Gbile Akanni and Olukoya), 30 sermons in total. Selection is purposive at this stage, not random. No final eligibility decision is claimed.

## Progress

Seven ASR configurations have been run on one ten-minute development clip. Descriptive analysis rendered locally in R 4.5.0. Independent human reference transcription, WER/CER, unseen-sermon evaluation, final sermon selection, full corpus correction, discourse annotation, MFA and acoustic analysis remain pending. See `Benchmark/pilot_descriptive_verified.csv` and `Metadata/ASR_development_log.md`.

## Preliminary results

See [Results](Results/README.md) for the locally rendered R benchmark's descriptive tables, lexical occurrence counts and interpretation. Hotword-enabled configurations produced five occurrences of *fiery judgment* compared with two for English-constrained medium without contextual biasing. These are output counts, not verified recognition accuracy. The pilot vocabulary was informed by the same clip; independent evaluation is pending.

## Repository contents

- `Scripts/`: existing extraction and human correction/package tools.
- `NEPC_ASR_Benchmark.Rmd`: benchmark notebook, requiring private inputs.
- `ANNOTATOR_GUIDE.md`: transcription instructions.
- `Metadata/`: schema, experiment register and development records.
- `Documentation/`: methodology, decisions and technical issues.

## Reproduction with authorized local data

Python 3.10+, FFmpeg/ffprobe and faster-whisper (pilot 1.2.1); R 4.5.0 with jsonlite, knitr, rmarkdown. The repository intentionally excludes source audio, raw ASR JSONs, human transcripts and text-bearing annotations. Use the existing private NEPC_Human_Transcription_Package for actual analysis. To run this copy of the notebook, privately copy `Benchmark/ASR_Outputs/EXP01.json` through `EXP07.json` into the corresponding ignored directory; then run from repository root `Rscript -e 'rmarkdown::render("NEPC_ASR_Benchmark.Rmd", params=list(package_root=normalizePath(".")))'`. The notebook does not compute WER until the verified private reference is installed. For human package generation, use the original private working package, not this staging copy (blind templates and local assignment register are not distributed here). See DATA_ACCESS.md.

## Citation and permissions

See CITATION.cff for provisional software/project citation. No DOI or formal corpus release exists. No redistribution license for sermon content is asserted. Code licensing is pending author decision.
