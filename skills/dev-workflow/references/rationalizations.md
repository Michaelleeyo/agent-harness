# Clarification & Evidence Level Reference

## 4 Triggers for the Clarification Gate

1. **Ambiguous Target Scope**: Multiple modules or entry points could match and cannot be disambiguated from source.
2. **Legacy Compatibility Unknown**: Unclear whether schema/payload changes must remain backward-compatible with historical records.
3. **Target Environment Unknown**: Unclear whether verification stops locally or targets dev/staging/prod.
4. **Authorization Boundary Unknown**: Irreversible operations, data migrations, or external outbound side effects without explicit approval.

## Evidence Levels (L1–L5)

- **L1**: Static source reading or configuration inspection.
- **L2**: Local syntax, type, or static rule checks.
- **L3**: Local automated unit or isolated integration tests (with redacted proof output).
- **L4**: Real target-environment API or end-to-end execution with independent state re-read.
- **L5**: Real interactive UI execution with masked before/after screenshots and visual review.
