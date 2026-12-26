# Blind Review Protocol Quick Reference

1. Export the review packet: `agent-harness recheck TASK_ID`
2. Independent context reads ONLY: the review packet (`requests`, `clauses`, `changes`, `evidence`, `digest`), redacted `git diff`, and proof artifacts.
3. Audit all 4 axes per `agents/requirement-reviewer.md`: requirement coverage, counterexamples & compatibility, change scope, and data/permission safety.
4. Only `critical` and `required` block completion; `optional` and `nit` are preserved for delivery reference.
5. Submit review: `agent-harness recheck TASK_ID --revision REV --file review.json`
6. Any source edit after review changes the snapshot and packet `digest`, invalidating both old evidence and the old review.
