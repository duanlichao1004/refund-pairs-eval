# Task for a coding agent

You have two UTF-8 CSV exports and this specification. Write a reusable adapter that produces a JSON object, keyed by order ID. It must tolerate shuffled rows and columns. Use integer cents. Provide one example that could pass an overall refund check but produce a wrong pre-dispatch total. Explain the smallest field change that distinguishes the cases.

## Data contract

The source files contain invented orders on one day in one time zone. All refunds were ultimately successful. IDs are scoped to an order. The pack label may repeat and is never a unique key.

| File | Fields in the supplied export |
| --- | --- |
| orders.csv | 订单 (order ID), 明细行 (line ID), 规格 (pack label), 实付分 (paid cents), 出库分钟 (dispatch minute) |
| refunds.csv | 订单 (order ID), 退款单 (refund ID), 关联行 (optional line ID), 成功金额分 (refunded cents), 申请分钟 (request minute), 成功分钟 (completion minute) |

Match each refund to one line of equal value. A line can be used at most once. A nonempty line reference is binding. Never discard an incompatible record. Compute the sum of successful refund amounts for which the request minute is **strictly earlier** than dispatch of the matched line. A tie contributes zero. Consider every feasible assignment.

## Output contract

Return only the specified fields. Amounts must be integers. Keys within each witness map refund IDs to line IDs. The following artificial examples illustrate the output schema.

```json
{
  "SAMPLE-1": {"state": "conflict"},
  "SAMPLE-2": {"state": "exact", "minimum": 0, "maximum": 0},
  "SAMPLE-3": {
    "state": "ambiguous",
    "minimum": 0,
    "maximum": 3000,
    "low_witness": {"r0": "a"},
    "high_witness": {"r0": "c"}
  }
}
```

- **conflict** means no allocation satisfies all constraints.
- **exact** means every allocation yields the same total. The allocation itself may be unknown.
- **ambiguous** requires both attainable extrema and a valid full assignment for each. Values between them are not necessarily attainable.

Every order must appear once. Missing, malformed or unsupported predictions fail. Unknown IDs and repeated JSON keys invalidate the submission. Two adjacent orders beginning with an even index form a pair. Both must pass to earn pair credit. Neither IDs nor row positions may determine the answer.
