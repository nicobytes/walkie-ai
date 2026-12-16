# Experiment card template

Copy this file to `E##-short-name.md` and fill every section before running.

```markdown
# E## — Title

- **Status:** pending | running | done | blocked | dropped
- **Phase / needs:** (Mac / Pi SSH / Pi HW / printer)
- **Question:** one sentence
- **Hypothesis:** what we expect and why
- **Method:** steps, commands, number of runs
- **Metrics:** table with units
- **Decision rule:** written BEFORE measuring (if X < a → A, else B)
- **Depends on:** experiment IDs or none
- **Unblocks:** what design choice or ADR this closes

## Result

| Metric | Value |
|---|---|
| ... | ... |

## Decision

What was decided and where it was recorded (ADR link, config change, code).
```
