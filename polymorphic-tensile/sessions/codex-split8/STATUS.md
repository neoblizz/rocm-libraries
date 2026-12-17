Phase: BUILD
Done: S0–S3. 177 registered, 531/531 CPU packets verified. Review-9 S0 and steer-8 S1 addressed. Review-9 PRE-DECODE and steer-8 S2: exclude all wave-2 kernel exposures even without timing. Drop typed macro and shape matches too.
Next: Freeze 57 rows and driver hashes, require whole pool idle after wave 2, use ptq timed 84a484854ac under pool lock, require both top-1 picks and bitwise gates before timing. Cross-check actual wave 2 when published.
Blockers: None. No CPU clock assumption for the busy rate.
Last-updated: 2026-12-17T10:31:55-08:00

Summary:
Wave 2: 25 common UIDs but 44 common symbols AND bodies; no GPU results used.
Strict 57-case subset in graph/split8/wave2.json (a1cd680e); no replacements.
BF16 35 and FP16 22, NT/TT, 33 typed macros. CPU only so far.
Freeze before ABBA, only after wave 2 ends. First results due 11:30 PST.
