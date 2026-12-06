# Vibration Trend Classification and Onset Estimation

[![make.fun · u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08](https://make.fun/badge/u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08.svg)](https://make.fun/bounty/u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08?utm_source=github&utm_medium=readme&utm_campaign=u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08)
[![rank](https://make.fun/badge/u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08/JEFF4RICHA/makefun-vibration-v2/rank.svg)](https://make.fun/bounty/u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08)
[![reward](https://make.fun/badge/u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08/JEFF4RICHA/makefun-vibration-v2/reward.svg)](https://make.fun/bounty/u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08?utm_source=github&utm_medium=readme&utm_campaign=u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08)

Built for the [make.fun bounty "Vibration Trend Classification and Onset Estimation"](https://make.fun/bounty/u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08) ($20, winner takes all).

**What it does:** reads an irregularly sampled vibration series, classifies its underlying trend and estimates when its baseline changed.

## Labels

- `sustained_rise` — the baseline keeps rising through the end.
- `step_stable` — the baseline moves to a persistent higher plateau.
- `spike_recovery` — a genuine multi-day elevation peaks and then recovers toward the earlier baseline.
- `no_change` — the baseline stays essentially unchanged.
- `insufficient_data` — fewer than 15 active readings, a span under 14 days, or only a short terminal departure (rules A/B/C).

## How it works

`main.py` (Python 3.13 standard library only) filters low inactive readings and isolated sensor glitches, works on the log amplitude, then fits flat / step / ramp / triangle templates with a robust loss and picks the best fit. Onset is estimated from the raw (unbinned) timestamps so it lands within the required ±4 days.

## Run it

`main.py` reads a UTF-8 JSON line from a `.in` file in `MAKEFUN_INPUT_DIR` (default `/input`) and writes a UTF-8 JSON line to the matching `.out` file in `MAKEFUN_OUTPUT_DIR` (default `/output`).

## Development score

100/100 on the 8 public examples (grade-local, all 8 dev tests passed).
