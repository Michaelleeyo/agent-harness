Follow the 5-step debugging discipline: Reproduce -> Localize -> Minimize -> Fix -> Guard.
1. Reproduction evidence format: record `Entry & Input / Actual Failure / Expected Outcome / Redacted Evidence (log, response, screenshot, or file path)`. Mark hypotheses explicitly if unverified; never edit based on guesses.
2. Root-cause precision: pinpoint the exact `file:line`, triggering branch, and state condition; audit shared callers before making the minimal change.
3. Counterexample coverage: re-test the original failing scenario first, then verify related counterexamples (boundary values, legacy payloads, adjacent entry points). Never mark `passed` without covering the original scenario.
4. Two-round stop-loss: if two consecutive fix attempts fail or introduce new errors, stop immediately and re-verify the reproduction baseline and call-chain assumptions.
