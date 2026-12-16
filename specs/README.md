# specs — how this project is designed

The device is **not** designed up front. It is built by running small, numbered
experiments. Each one answers a single question with a number, and the number
becomes a decision in code.

```
000-objective.md ──► experiments/E##-*.md ──► decisions/####-*.md ──► code
        ▲                    │                        │
        └──── constraints.md ┘                        ▼
                  backlog.md tracks status        docs/architecture.md
```

## Rules

1. **One experiment, one question.** If a card needs two answers, split it.
2. **Write the decision rule before measuring.** "If X < 2.5 s → A, else B".
   No rule, no experiment.
3. **No result, no decision.** An experiment is `done` only with numbers in
   its result table and a decision recorded (in the card or in `decisions/`).
4. **No design by guesswork.** If a design choice is not covered by the
   objective, constraints, or an experiment, add a card first.
5. **Refining is expected.** An experiment may update `constraints.md` or the
   objective if a measurement invalidates an assumption. Record the change;
   never bend the numbers to keep an assumption alive.

## Files

| File | Purpose |
|---|---|
| `000-objective.md` | What the final device is, and what it is not |
| `constraints.md` | Hardware, product and engineering constraints |
| `backlog.md` | Status of every experiment and what it unblocks |
| `experiments/` | One card per experiment (`_template.md` is the template) |
| `decisions/` | ADRs: accepted choices with their rationale and evidence |

## Status values

`pending` · `running` · `done` · `blocked` (with blocker noted) · `dropped`
(with replacement experiment or reason).
