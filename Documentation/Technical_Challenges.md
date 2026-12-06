# Technical challenges and decisions

- OneDrive read/timeout and limited storage: use local staged compressed recordings, RAM decoding and checkpointed screening; preserve archived originals.
- Automatic language detection produced implausible multilingual output in the pilot; English-constrained decoding improved coherence qualitatively, not yet WER verified.
- Shell parsing errors: Python/R source belongs in scripts or respective consoles; use python3 and Rscript commands from zsh.
- FileExistsError: intentional overwrite protection; inspect existing outputs rather than deleting or rerunning.
- Manifest KeyError: UTF-8 BOM-compatible CSV reading (`utf-8-sig`) resolves header access; no approval flags changed.
- Raw ASR endpoint overruns: 0–1940 ms across pilot; worksheet capped at 600 seconds. No word-level timing correction claimed.
- Historical JSON lacks contextual parameter provenance; retain actual Mac wrapper and baseline snapshot. Baseline previous-text conditioning explicitly false.
- R Markdown descriptive render confirmed on Mac. Human-dependent scoring and full-sermon generation remain unvalidated.
