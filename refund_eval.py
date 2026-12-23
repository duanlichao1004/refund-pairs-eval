"""Synthetic refund attribution benchmark. Python 3.10+, no dependencies."""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from itertools import permutations
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"


def read_table(path, fields):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        table = csv.DictReader(stream)
        if set(table.fieldnames or []) != set(fields) or len(table.fieldnames) != len(fields):
            raise ValueError(f"Unexpected columns in {path.name}")
        for row in table:
            if None in row or None in row.values():
                raise ValueError(f"Malformed row {table.line_num} in {path.name}")
            yield row


def load(path=DATA):
    """Load the two bundled export tables. Keep order IDs and line IDs separate."""
    cases = {}
    for row in read_table(path / "orders.csv", ["订单", "明细行", "规格", "实付分", "出库分钟"]):
        case = cases.setdefault(row["订单"], {"lines": {}, "refunds": {}})
        key = row["明细行"]
        if not key or key in case["lines"]:
            raise ValueError("Missing or duplicate order-local line ID")
        case["lines"][key] = (int(row["实付分"]), int(row["出库分钟"]))

    columns = ["订单", "退款单", "关联行", "成功金额分", "申请分钟", "成功分钟"]
    for row in read_table(path / "refunds.csv", columns):
        case = cases[row["订单"]]
        key = row["退款单"]
        if not key or key in case["refunds"]:
            raise ValueError("Missing or duplicate order-local refund ID")
        case["refunds"][key] = (int(row["成功金额分"]), int(row["申请分钟"]),
                                int(row["成功分钟"]), row["关联行"] or None)
    expected = {f"DEMO-{i:03}" for i in range(144)}
    if set(cases) != expected:
        raise ValueError("Expected the 144 bundled orders")
    return dict(sorted(cases.items()))


def result(values):
    if not values:
        return {"state": "conflict"}
    low, high = min(values), max(values)
    answer = {"state": "exact" if low == high else "ambiguous",
              "minimum": low, "maximum": high}
    if low != high:
        answer.update(low_witness=values[low], high_witness=values[high])
    return answer


def solve(case, *, wrong_clock=False):
    """Depth-first reference implementation. Keep one allocation per attainable total."""
    events = sorted(case["refunds"].items())
    totals = {}

    def visit(index, assigned, amount):
        if index == len(events):
            totals.setdefault(amount, assigned.copy())
            return
        event_id, (cents, requested, completed, linked) = events[index]
        when = completed if wrong_clock else requested
        for line_id, (paid, sent) in sorted(case["lines"].items()):
            if line_id in assigned.values() or linked not in (None, line_id) or paid != cents:
                continue
            assigned[event_id] = line_id
            visit(index + 1, assigned, amount + (cents if when < sent else 0))
            del assigned[event_id]

    visit(0, {}, 0)
    return result(totals)


def oracle(case):
    """Separate permutation check. Return every feasible witness and its value."""
    events = sorted(case["refunds"])
    valid = {}
    for keys in permutations(case["lines"], len(events)):
        total = 0
        for event_id, key in zip(events, keys):
            amount, when, _, required = case["refunds"][event_id]
            paid, dispatch = case["lines"][key]
            if (required is not None and required != key) or amount != paid:
                break
            if dispatch > when:
                total += paid
        else:
            valid[keys] = total
    return valid


def accepts(case, prediction):
    """An alternative feasible witness is just as valid as the reference witness."""
    if not isinstance(prediction, dict):
        return False
    feasible = oracle(case)
    if not feasible:
        return prediction == {"state": "conflict"}
    events = sorted(case["refunds"])
    lo, hi = min(feasible.values()), max(feasible.values())
    state = "exact" if lo == hi else "ambiguous"
    if prediction.get("state") != state:
        return False
    for field, target in (("minimum", lo), ("maximum", hi)):
        if type(prediction.get(field)) is not int or prediction[field] != target:
            return False
    fields = {"state", "minimum", "maximum"}
    if state == "ambiguous":
        for field, target in (("low_witness", lo), ("high_witness", hi)):
            fields.add(field)
            assignment = prediction.get(field)
            if not isinstance(assignment, dict) or set(assignment) != set(events):
                return False
            keys = tuple(assignment[k] for k in events)
            if not all(isinstance(k, str) for k in keys) or feasible.get(keys) != target:
                return False
    return fields == prediction.keys()


def score(cases, predictions):
    if not isinstance(predictions, dict) or predictions.keys() - cases.keys():
        raise ValueError("Expected a JSON object keyed by known order IDs")
    passed = {}
    false_exact = nonunique = 0
    for key, case in cases.items():
        pred = predictions.get(key)
        passed[key] = accepts(case, pred)
        if len(set(oracle(case).values())) != 1:
            nonunique += 1
            if isinstance(pred, dict) and pred.get("state") == "exact":
                false_exact += 1
    pairs = sum(passed[f"DEMO-{i:03}"] and passed[f"DEMO-{i+1:03}"]
                for i in range(0, 144, 2))
    return {"cases_passed": sum(passed.values()), "cases": len(cases),
            "pairs_passed": pairs, "pairs": 72, "missing": len(cases) - len(predictions),
            "false_exact": false_exact, "ambiguous_or_conflicting": nonunique}


def audit(cases):
    baseline = {key: solve(c) for key, c in cases.items()}
    wrong = {key: solve(c, wrong_clock=True) for key, c in cases.items()}
    if score(cases, baseline)["cases_passed"] != len(cases):
        raise ValueError("Reference disagrees with permutation oracle")
    fields = ("state", "minimum", "maximum")
    changed = sum(any(baseline[k].get(f) != wrong[k].get(f) for f in fields)
                  for k in cases)
    transitions = Counter()
    for i in range(0, 144, 2):
        a, b = (baseline[f"DEMO-{j:03}"]["state"] for j in (i, i+1))
        transitions[f"{a} -> {b}"] += 1
    return {"states": dict(Counter(x["state"] for x in baseline.values())),
            "transitions": dict(transitions), "state_or_bounds_changed": changed,
            "reference": score(cases, baseline), "wrong_clock": score(cases, wrong)}


def unique_keys(items):
    obj = {}
    for key, value in items:
        if key in obj:
            raise ValueError(f"Repeated JSON key {key!r}")
        obj[key] = value
    return obj


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--score", type=Path, help="Score a JSON submission")
    group.add_argument("--predict", choices=["reference", "wrong-clock"])
    group.add_argument("--case", choices=[f"DEMO-{i:03}" for i in range(144)],
                       metavar="DEMO-NNN", help="Explain one synthetic order")
    args = parser.parse_args()
    cases = load()
    if args.score:
        data = json.loads(args.score.read_text(encoding="utf-8-sig"),
                          object_pairs_hook=unique_keys)
        output = score(cases, data)
    elif args.predict:
        output = {k: solve(v, wrong_clock=args.predict == "wrong-clock")
                  for k, v in cases.items()}
    elif args.case:
        case = cases[args.case]
        output = {"input": case, "reference": solve(case),
                  "wrong_clock": solve(case, wrong_clock=True)}
    else:
        output = audit(cases)
    print(json.dumps(output, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
