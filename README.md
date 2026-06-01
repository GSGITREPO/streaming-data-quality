# streaming-data-quality

A small, **dependency-light** data-quality validation library for streaming and
batch data pipelines. Pure Python standard library — no pandas, no heavyweight
framework — so it drops into a Kafka consumer, a Flink/Spark UDF, an ETL job, or
a serverless function without dragging a dependency tree behind it.

The idea: define quality **rules** declaratively, run a record (or a batch) past
them, and get back a structured **result** you can route — pass records onward,
quarantine failures to a dead-letter topic, and emit metrics.

All code is original and generic. No proprietary or employer data is included.

## Why another DQ library?

Most data-quality tooling assumes a DataFrame and a batch world. In a streaming
pipeline you often validate **one event at a time**, on the hot path, where every
import and allocation counts. This library is built for that case first and works
for batch as a convenience.

## Core concepts

- **Rule** — a single, named check against one field or the whole record.
  Built-ins: `NotNull`, `OfType`, `InRange`, `InSet`, `MatchesRegex`,
  `MaxLength`, `Custom` (bring your own predicate).
- **RuleSet** — an ordered collection of rules with a severity policy.
- **Severity** — `ERROR` (fails the record) vs `WARN` (annotates but passes).
- **ValidationResult** — per-record outcome: `is_valid`, the list of violations,
  and which severities fired. Easy to serialize for a dead-letter payload.

## Quick start

```python
from dq import RuleSet, NotNull, OfType, InRange, InSet, MatchesRegex, Severity

orders = RuleSet([
    NotNull("order_id"),
    MatchesRegex("order_id", r"^ORD-\d{6}$"),
    NotNull("customer_id"),
    OfType("quantity", int),
    InRange("quantity", minimum=1, maximum=10_000),
    InSet("currency", {"USD", "EUR", "GBP"}),
    InRange("unit_price", minimum=0.01, severity=Severity.WARN),  # a price of 0 is suspicious, not fatal
])

record = {"order_id": "ORD-000123", "customer_id": "C-9", "quantity": 3,
          "currency": "USD", "unit_price": 19.99}

result = orders.validate(record)
if result.is_valid:
    emit_downstream(record)
else:
    dead_letter(record, reason=result.to_dict())
```

## Streaming usage pattern

```python
for event in kafka_consumer:               # one message at a time
    result = orders.validate(event.value)
    if result.is_valid:
        producer.send("orders.clean", event.value)
    else:
        producer.send("orders.dlq", {
            "payload": event.value,
            "violations": result.to_dict(),
        })
        metrics.increment("dq.rejected", tags={"topic": "orders"})
```

## Batch usage

```python
summary = orders.validate_batch(list_of_records)
print(summary.passed, summary.failed)      # counts
print(summary.violation_counts_by_rule())  # which rules fire most — data-quality dashboard fuel
```

## Design goals

1. **Zero required third-party dependencies** — stdlib only.
2. **Fast per-record path** — rules are simple callables; no reflection per call.
3. **Serializable results** — every violation round-trips to JSON for a DLQ.
4. **Composable** — rules and rulesets are plain objects; build them however.
5. **Observable** — batch summaries surface the rules that fail most, so you can
   fix data at the source instead of forever quarantining.

## Running the tests

```bash
python -m pytest -q          # uses only stdlib + pytest
```

## License

MIT — see [LICENSE](LICENSE). Educational sample; use freely.
