# How the reservation policy was selected

A warehouse must make an all-or-nothing choice for each store order. We separated the physical checks from the ranking. [OpenEvolve](https://github.com/codelion/openevolve) proposed four integer weights. The [evaluator](evaluator.py) reads JSON only and gives malformed or out-of-range candidates zero. Model output cannot change order IDs, quantities, expiry limits, feasibility checks or the protected period.

## Reproduce the published scores

Point `RUSH_DATASET` at the organizer's pinned dataset and run from the repository root. Only the Python standard library is required.

```sh
export RUSH_DATASET=/tmp/holiday-sco-case/dataset
python3 evolution/replay.py
```

The [recorded search](../verification/evolution.json) contains 24 iterations. Three proposed the unchanged parent and three scored zero for invalid weights. Trial 7 produced the shipped [100, 10, 10, 10] policy. Replay checks the 21 scores and the selected weights.

## Training and holdout

* Use only **Closed** orders for ranking experiments. Group them by committed ship date, retain the 13 days with at least 100 orders each and replay each day against 60%, 100% and 140% of the snapshot's safe stock. These are stress tests, not reconstructions of historical stock balances. Freeze the first quarter in placement and ID order.
* For each remaining part, measure unmet demand as a fraction of demand in thousandths. For each order, multiply that pressure by required units and sum over parts. Lower rank wins. Rank equals scarcity weight times that cost, minus basket weight times 1,000 per basket, minus value weight times order cents divided by five (rounded down), plus urgency weight times 100 per day from the first flexible shipment. Break ties by committed ship date, placement date and ID. Dates coincide within each training group, so the urgency coefficient is uncalibrated on those groups.
* Average each candidate's ratios to date-priority packing over all 39 replays. Fitness weights complete orders at 50%, baskets at 30% and covered face value at 20%. The baseline is 1.000000 and the selected policy scores 1.039005. The score is an offline metric, not a contest ranking.
* Reserve the **Open** orders for the final check. No order IDs, prices, bills of materials or stock records go to the model. The application loads only the selected weights and falls back to the date-priority plan if any of the three totals drops or none improves.

## Run a fresh search

The original run used Python 3.12 on Apple Silicon with Qwen3.5-0.8B-MLX-4bit already present locally. In a separate virtual environment install `openevolve==0.4.1`, `mlx-lm==0.32.2` and `mlx==0.32.5`. The server is local to the experiment. In one terminal set `MODEL_DIR` to the directory containing the MLX weights and run the following command.

```sh
HF_HUB_OFFLINE=1 mlx_lm.server --host 127.0.0.1 --port 18767 --model "$MODEL_DIR" \
  --chat-template-args '{"enable_thinking":false}' --decode-concurrency 1
```

In another terminal with the same environment activated, run from the repository root.

```sh
export RUSH_DATASET=/tmp/holiday-sco-case/dataset
openevolve-run evolution/seed.json evolution/evaluator.py \
  --config evolution/config.yaml --iterations 24 --output /tmp/rush-search
```

Stop the model server after training. Sampling can vary. Compare any replacement against the fixed holdout before changing the shipped policy. The application requires neither a model nor an API key.

## Benchmark a delivery after booking

For the [receipt experiment](receipts.py) we reserve all feasible bookings in date order before simulating a candy delivery. We test 5, 10, 25 and 50 packs on each of the same 13 closed-order dates. We measure **additions only** against a date-order refill on the residual stock, with the same 50/30/20 objective as above. These 52 stress tests assume immediate picking. Their scores use a different denominator from the original 39 reservation tests.

The [24-trial run](../verification/receipt-search.json) produced 22 scored proposals, including five invalid candidates scored at zero. Two unchanged proposals were skipped. Trial 10 selected [100, 9, 1, 3] with a score of 1.744806. On the open queue, seven extra packs bring the benchmark to 89 orders, 182 baskets and $9,083.18. The [exact planner](../scripts/receipts.js) checks expiry on each ship date and reaches $9,088.18 at the same counts. The benchmark serves as a comparison. The original on-hand policy and pick lists stay unchanged.

Run `python3 evolution/replay.py` with the pinned dataset to replay both searches. For a new receipt run, use the local model server above and a separate output directory.

```sh
openevolve-run evolution/seed.json evolution/receipts.py \
  --config evolution/config.yaml --iterations 24 --output /tmp/rush-receipt-search
```
