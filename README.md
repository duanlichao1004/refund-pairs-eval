# Refund Pairs Eval

**Can a reconciliation program be wrong while every refund still balances?**

![Reference rule passes 72 of 72 pairs. The deliberately wrong clock passes 27.](comparison.png)

An offline evaluation for coding agents and data pipelines. Two synthetic Chinese-language exports contain 144 orders in 72 pairs. Within each pair, one refund gains a line reference. That single edit can resolve uncertainty, expose inconsistent evidence, or leave the answer unchanged.

[Open the task specification](TASK.md) · [Inspect the results](results.json) · [中文说明](README.zh-CN.md)

## A case you can check by hand

In DEMO-018, lines a and b ship at 09:00 and line c at 11:00. All cost 3,000 cents. The customer requests one full refund at 10:00, which settles at noon. If the refund covers a, the pre-dispatch amount is zero. If it covers c, it is 3,000 cents. Both interpretations balance the same order. DEMO-019 links the refund to a, making zero the only possible answer.

## Run locally

Python 3.10 or later. No packages, network access, credentials, or API credits required. Open index.html directly to inspect the example offline, or run the following in the project folder.

```sh
python3 refund_eval.py
python3 refund_eval.py --case DEMO-018
python3 -m unittest -v
python3 refund_eval.py --predict wrong-clock > predictions.json
python3 refund_eval.py --score predictions.json
```

## Reproduced results

| Rule | Orders passing | Both cases passing | False exact claims on 73 non-unique or infeasible inputs |
| --- | ---: | ---: | ---: |
| Full enumeration using request time | 144 / 144 | 72 / 72 | 0 |
| Deliberate error using completion time | 69 / 144 | 27 / 72 | 28 |

Substituting the completion timestamp leaves every event amount untouched. It changes the status or bounds for 75 orders. The correct outcomes comprise 71 exact totals, 28 ambiguous totals and 45 conflicting records. Adding a reference resolves 16 ambiguous cases and turns 13 previously feasible cases into conflicts.

These are deterministic checks on deliberately constructed fixtures. No model has been evaluated. The frequency of each error says nothing about its prevalence in retail operations.

## Evaluate an adapter

1. Give the developer or agent only TASK.md and the two files in data/. Keep the solver and labels separate. For a blind study, reserve new independent layouts and orders before any model sees them. This public set is a development example.
2. Ask for the JSON predictions specified in TASK.md. Run the scorer on the predictions. It reads JSON and never executes submitted code.
3. Report both case and pair counts, missing outputs and false exact claims. A missing order fails its pair. The scorer validates each witness with an independent permutation check and accepts alternative valid witnesses. A false exact claim is an explicit exact answer for an ambiguous or conflicting order.

## Scope and provenance

The included Python reference uses depth-first search. A second enumeration checks the answers. These algorithms are intentionally limited to small cases. Partial refunds, fees, exchanges, missing event histories and real customer records are out of scope. Do not use this example to make production decisions.

The code, documentation and synthetic examples were developed with OpenAI Codex assistance. This is an independent project. No customer exports, model outputs from a benchmark run, or employer information are included.

Contributions are welcome as small synthetic examples with an expected result and an explanation. Never include customer records, credentials, or private exports.
