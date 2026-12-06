# Contextual ASR development pilot

All seven configurations use KUM_ESCH_01, source 01:15:00–01:25:00 (600 seconds). Configuration labels follow the historical experiment register; not all decoding settings are stored in the historical JSONs.

| Experiment | Configuration | Units | Words | Empty seconds | Text coverage (%) | Fiery judgment occurrences |
|---|---|---:|---:|---:|---:|---:|
| EXP01 | Medium Auto | 163 | 715 | 69.68 | 88.387 | 0 |
| EXP02 | Medium English | 85 | 1058 | 0.32 | 99.947 | 2 |
| EXP03 | Large-v3 English | 106 | 1064 | 10.42 | 98.263 | 1 |
| EXP04 | Prompt only | 77 | 1068 | 0 | 100 | 1 |
| EXP05 | Hotwords only | 70 | 1056 | 0 | 100 | 5 |
| EXP06 | Prompt + hotwords | 70 | 1058 | 0 | 100 | 5 |
| EXP07 | Previous text | 87 | 1057 | 0.92 | 99.847 | 0 |

English-constrained medium produced more worksheet words and less blank interval time than automatic language selection. Hotword-enabled configurations yielded more occurrences of the target phrase than the English baseline or prompt alone. Larger model size did not eliminate competing lexical forms. Previous-text conditioning produced a different distribution of lexical alternatives; error propagation is a hypothesis, not an established mechanism.

Text coverage is the proportion of worksheet duration assigned nonempty text, not speech recall. Correction units are not discourse units, and their count is not measured human effort. Lexical counts do not establish correct recognition without listening. EXP05 and EXP06 have raw endpoints extending 1940 ms beyond the review interval; worksheet boundaries are clipped, but boundary-word effects need review. The vocabulary was informed by this development recording. No inferential tests, WER, CER or final model selection are justified yet. Future evaluation must use an independently verified full-clip reference and held-out sermons with frozen vocabulary. The production corpus requires 100% manual audio-based correction before definitive discourse segmentation and MFA.
