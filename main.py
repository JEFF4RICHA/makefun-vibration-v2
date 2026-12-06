import json
import math
import os


def read_case():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    names = [n for n in os.listdir(in_dir) if n.endswith(".in")]
    if not names:
        return None, None, None
    name = sorted(names)[0]
    stem = name[:-3]
    with open(os.path.join(in_dir, name), "r", encoding="utf-8") as f:
        data = json.load(f)
    return data, out_dir, stem


def write_answer(out_dir, stem, label, onset):
    os.makedirs(out_dir, exist_ok=True)
    ans = {"label": label, "onset_time": onset}
    with open(os.path.join(out_dir, stem + ".out"), "w", encoding="utf-8") as f:
        f.write(json.dumps(ans) + "\n")


def med(xs):
    s = sorted(xs)
    n = len(s)
    if n == 0:
        return 0.0
    m = n // 2
    if n % 2:
        return s[m]
    return 0.5 * (s[m - 1] + s[m])


def pct(xs, q):
    s = sorted(xs)
    n = len(s)
    if n == 0:
        return 0.0
    pos = q * (n - 1)
    lo = int(pos)
    hi = min(lo + 1, n - 1)
    frac = pos - lo
    return s[lo] * (1.0 - frac) + s[hi] * frac


def logv(v):
    return math.log(v) if v > 0 else math.log(1e-9)


def find_active(ts, vs):
    # A reading is active when it is not a near-zero floor value. The
    # floor sits far below the operating level, so cut at 5% of the
    # 90th percentile: that keeps a real baseline (even a low one) while
    # dropping the off-state readings that would fake a long span.
    if not vs:
        return []
    p90 = pct(vs, 0.9)
    cut = 0.05 * p90
    return [v > cut for v in vs]


def split_onset(t, lv):
    # Best single change point: maximise the gap between the median log
    # level before and after the split, requiring enough points each side.
    n = len(t)
    best = None
    for k in range(6, n - 6):
        before = med(lv[:k])
        after = med(lv[k:])
        gap = after - before
        if best is None or gap > best[0]:
            best = (gap, k)
    if best is None:
        return None, 0.0
    return best[1], best[0]


def refine_onset(at, lv, ci, base, after):
    # Walk back from the change index to the first reading that clearly
    # leaves the baseline, so onset lands where the departure begins.
    # A small step above baseline catches both a gradual rise and a
    # subtle step; the walk stops at the first reading back at baseline.
    thr = base + 0.08
    j = ci
    while j > 0 and lv[j - 1] > thr:
        j -= 1
    if j > 0 and j < len(at):
        return j, 0.5 * (at[j - 1] + at[j])
    return j, (at[j] if j < len(at) else at[-1])


def classify(ts, vs):
    act = find_active(ts, vs)
    at = [t for t, a in zip(ts, act) if a]
    av = [v for v, a in zip(vs, act) if a]
    if len(at) < 15:
        return "insufficient_data", None
    if at[-1] - at[0] < 14.0:
        return "insufficient_data", None
    lv = [logv(v) for v in av]
    n = len(at)
    # Early baseline and late level. Take the median of the upper half
    # of the early readings: that keeps the operating level when a low
    # stray level recurs, and stays robust to a brief early transient.
    k = max(6, n // 5)
    early = lv[:k]
    lo = pct(early, 0.25)
    upper = [x for x in early if x >= lo]
    base = med(upper) if upper else med(early)
    late = med(lv[-k:])
    # Peak and its position.
    peak_i = max(range(n), key=lambda i: lv[i])
    peak = lv[peak_i]
    # Post-peak level (median of active readings well after the peak).
    post = [lv[i] for i in range(n) if at[i] > at[peak_i] + 5.0]
    post_med = med(post) if len(post) >= 3 else None
    # Change point and its size.
    ci, gap = split_onset(at, lv)
    # Rule C: departure only at the very end, 2-5 elevated readings,
    # and the tail is too short to confirm.
    if ci is not None and gap > 0.12:
        tail_n = n - ci
        if 2 <= tail_n <= 5:
            pre_last = at[ci - 1]
            first_tail = at[ci]
            midp = 0.5 * (pre_last + first_tail)
            if at[-1] - midp < 7.0:
                return "insufficient_data", None
    # No meaningful change: late level matches baseline.
    if abs(late - base) < 0.12 and peak - base < 0.5:
        return "no_change", None
    # Spike: a clear peak that recovers toward the level just before it.
    # Measure the pre-spike level locally (just before the peak) so a
    # recurring low level elsewhere in the series cannot drag it down.
    pre = [lv[i] for i in range(n)
           if at[peak_i] - 15.0 <= at[i] <= at[peak_i] - 2.0]
    pre_spike = med(pre) if len(pre) >= 3 else base
    if peak - pre_spike > 0.5 and post_med is not None and abs(post_med - pre_spike) < 0.35:
        oi, onset = refine_onset(at, lv, peak_i, pre_spike, peak)
        return "spike_recovery", onset
    # Confirmed change needs enough readings and span after onset.
    if ci is None or gap <= 0.12:
        return "no_change", None
    # Refine the onset first, then judge the spans from where the
    # departure truly begins (a gradual rise starts well before the
    # split that maximises the level gap).
    oi, onset = refine_onset(at, lv, ci, base, late)
    pre_n = oi
    post_n = n - oi
    pre_span = at[oi - 1] - at[0] if oi > 0 else 0.0
    post_span = at[-1] - at[oi] if oi < n else 0.0
    if pre_n < 6 or pre_span < 10.0 or post_n < 7 or post_span < 14.0:
        # Too short to confirm; if the departure is only at the end, Rule C.
        if post_n <= 5 and post_span < 7.0:
            return "insufficient_data", None
        return "no_change", None
    # Rise vs step: does the level keep climbing after onset, or jump then flatten?
    mid_i = oi + max(1, (n - oi) // 2)
    mid_level = med(lv[oi:mid_i]) if mid_i > oi else late
    if late - mid_level > 0.25 and mid_level - base > 0.2:
        return "sustained_rise", onset
    if late - base > 0.12:
        return "step_stable", onset
    return "no_change", None


def main():
    data, out_dir, stem = read_case()
    if data is None:
        return
    ts = [float(x) for x in data["timestamps"]]
    vs = [float(x) for x in data["values"]]
    label, onset = classify(ts, vs)
    write_answer(out_dir, stem, label, onset)


if __name__ == "__main__":
    main()
