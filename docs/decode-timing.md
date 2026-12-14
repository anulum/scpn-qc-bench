<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
SCPN-QC-BENCH — offline decoder timing
-->

# Decoder decision timing

Run the offline benchmark with the installed command from this checkout. It uses the Python standard library, and `python -m scpn_qc_bench.decode_timing` takes the same arguments.

```sh
scpn-qc-bench decode-timing audit \
  examples/decode-timing/trace.json examples/decode-timing/clock.json \
  --logical examples/decode-timing/logical.json
```

The example has three overlapping decisions, one deadline miss, 1,500 ns p95 end-to-end latency and 750,000 applications/s over a 4,000 ns window. The library entry `analyze(trace, clock, logical=None)` accepts the original UTF-8 JSON bytes. CLI exit 0 emits a valid report, including observed misses. Exit 2 indicates inadmissible input. Invalid command usage goes to stderr.

## Data exchange

The three JSON files in the example define the complete field names and nesting. Each document is limited to 4 MiB, has a closed field set and rejects duplicate JSON keys. IDs and opaque provenance references use 1–128 ASCII letters, digits, hyphens, dots or underscores. All digests are SHA-256 of original bytes. The trace declares one session, decoder revision, run/config digests, source scope (synthetic or host-executed), permissions reference, worker limit and calibrated clock snapshot digest. The local clock profile requires nanoseconds, a monotonic aligned timebase, an epoch ID, a positive resolution in ns and a calibration reference. A digest binds a declaration. The capture owner retains evidence for its asserted clock alignment. Events from other clocks must first be converted by their producer.

A round has one unique round ID and one unique attempt ID, ready time, start, finish, applied time and an absolute decision deadline. Integer timestamps run from zero through 2⁶³−1. Arrival times are nondecreasing. Start, finish and application may be null only as an unfinished suffix. Every observed event lies before the exclusive capture end and follows the previous event. Deadlines can extend beyond the capture. A trace contains 1–8192 rows. The submitted worker limit covers simultaneous service intervals. This profile admits one attempt per round. Retry aggregation needs a separate policy.

## Window and denominators

The report uses [start,end) on a single clock. The warm-up can begin before start. Pre-start arrivals are excluded from deadline and latency statistics. A carry-in application inside the window still contributes to throughput. Rows pending just before start count as initial backlog. End backlog is the count still pending just before end. The peak is evaluated **within** the window, after simultaneous completions and new arrivals are combined. A zero-duration decision consumes no outstanding interval. Completed services and outstanding decisions are counted separately. With incomplete initial backlog coverage, the report gives null for total backlog and total throughput, and reports the recorded applications separately.

For the arrival cohort the denominator for adjudicated deadlines is on-time plus missed. Count a missing application as missed once its deadline lies before end. Count it as censored when the deadline is at or beyond end. An application exactly at deadline succeeds. The report publishes arrivals, observed applications, queued/service/end-to-end durations per decision and nearest-rank p50/p95/p99 with sample counts for available pairs of timestamps. An empty sample yields null quantiles. Rate = recorded in-window applications × 10⁹ / declared duration in ns when coverage is complete. Counts of missing and censored decisions remain visible.

An optional local logical-outcome sidecar binds the exact trace, run/config digests, decoder revision, producer and evidence class. It supplies one boolean failure or explicit null for every arrival-cohort round/attempt. Missing rows, extra rows, duplicate identities, mismatched references or a warm-up outcome are refused. Report logical failures per observed **single-round trial**, the observed denominator and unknown outcomes. A multi-round memory experiment requires a separately qualified per-round estimator. A joint report presents the two denominators separately and cross-tabulates successes, failures and unknown logical outcomes against on-time, missed and censored deadlines. The producer includes the SHA-256 of its original observations. Source scope `host` describes host timestamps up to software application. Device feedback and hardware performance require a device capture with qualified timebase and instrumentation.
