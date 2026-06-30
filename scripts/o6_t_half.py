import numpy as np
import pandas as pd


def _t_half(g):
    """
    Time to half-maximal OD for a single growth curve.

    Steps
    -----
    1. Sort by time, smooth OD with a rolling median (window=3, centred) to
       suppress single-timepoint noise.
    2. Estimate the inoculation baseline as the minimum of the first 3 raw
       timepoints. Using the raw minimum (rather than a mean of smoothed values)
       avoids inflation from fast-growing cultures whose 3rd timepoint is already
       mid-exponential (the centred rolling window at position 2 borrows from the
       4th raw value, pulling the smoothed baseline upward).
    3. Locate the first plateau: smooth the derivative (rolling mean, window 3)
       and find its first sign change from positive to non-positive (first local
       maximum). If that peak is ≥ 40% of the global max, use it as od_max —
       this ignores any secondary growth after the initial plateau (biphasic
       curves) and avoids the global max inflating the threshold. If no reliable
       first plateau is found, fall back to the global maximum.
    4. If no reliable first plateau was found (monotonically rising curve), apply
       an end-slope check: if the mean OD of the last 3 timepoints exceeds the 3
       before by > 5% of total delta AND the culture is < 90% of the way to its
       computed maximum, the culture hasn't plateaued → return NaN. The 90%
       fraction_grown guard prevents rejecting slowly-rising cultures that have
       clearly crossed half-max and are just not perfectly flat at experiment end.
       (Plateau-confirmed curves skip this check entirely.)
    5. If delta (od_max − baseline) < 0.05 OD, the culture never grew → NaN.
    6. Define the half-max threshold as: baseline + (od_max − baseline) / 2.
    7. Find the two consecutive timepoints that bracket the crossing and
       linearly interpolate to get the exact crossing time (eliminates the
       systematic ~1-timepoint right-shift from discrete sampling).

    Returns
    -------
    pd.Series with:
        t_half  – interpolated time (h) at which OD crosses the half-max threshold
        y       – the threshold OD value (used to place visual markers on curves)

    Input expects a DataFrame group with columns 'time' and 'value'.
    """
    nan_result = pd.Series({"t_half": float("nan"), "y": float("nan")})

    g      = g.sort_values("time")
    smooth = g.set_index("time")["value"].rolling(3, center=True, min_periods=1).median()
    od_min = g["value"].iloc[:3].min()

    # ── find od_max from the first plateau (ignore post-plateau growth) ───
    dod     = smooth.diff().rolling(3, center=True, min_periods=1).mean()
    loc_max = (dod > 0) & (dod.shift(-1) <= 0)

    found_plateau = False
    if loc_max.any():
        t_peak = loc_max.idxmax()              # time of first local maximum
        if smooth[t_peak] >= 0.4 * smooth.max():
            od_max        = smooth[t_peak]
            found_plateau = True

    if not found_plateau:
        od_max      = smooth.max()
        delta_check = od_max - od_min
        # Check if still meaningfully rising at the end of the experiment.
        # Also allow t_half when the culture is ≥90% grown even if the tail
        # is not perfectly flat (slowly-rising near-plateau).
        if delta_check >= 0.05 and len(smooth) >= 6:
            end_growth     = smooth.iloc[-3:].mean() - smooth.iloc[-6:-3].mean()
            fraction_grown = (smooth.iloc[-3:].mean() - od_min) / delta_check
            if end_growth > 0.05 * delta_check and fraction_grown < 0.9:
                return nan_result

    delta = od_max - od_min
    if delta < 0.05:                           # culture didn't grow
        return nan_result

    # ── half-max crossing with linear interpolation ───────────────────────
    half_max = od_min + delta / 2
    above    = smooth[smooth >= half_max]
    if above.empty:
        return nan_result

    t1     = above.index.min()                 # first timepoint at or above threshold
    before = smooth[(smooth < half_max) & (smooth.index < t1)]

    if before.empty:
        # OD was already ≥ half_max at the first timepoint.
        # If it subsequently dips back below half_max, that first peak was an
        # overnight-inoculum burst — find the real crossing from below later.
        later_below = smooth[(smooth < half_max) & (smooth.index > t1)]
        if later_below.empty:
            # Stayed above throughout: genuine early grower, t_half ≈ first timepoint
            t = t1
        else:
            # OD recovered after the dip — find the next above-threshold segment
            later_above = above[above.index > later_below.index[0]]
            if later_above.empty:
                return nan_result              # never reached half_max again
            t1     = later_above.index[0]
            before = smooth[(smooth < half_max) & (smooth.index < t1)]
            if before.empty:
                t = t1
            else:
                t0 = before.index[-1]
                t  = t0 + (half_max - smooth[t0]) / (smooth[t1] - smooth[t0]) * (t1 - t0)
    else:
        t0 = before.index[-1]                  # last timepoint below threshold
        t  = t0 + (half_max - smooth[t0]) / (smooth[t1] - smooth[t0]) * (t1 - t0)

    return pd.Series({"t_half": t, "y": half_max})


def _lag(g, threshold=0.1, min_gap=4.0, min_od_gain=0.1):
    """
    Lag phase duration for a single growth curve.

    The lag is the start of the LAST *significant* growth phase — defined as
    the last above-threshold run whose OD gain (peak OD during the run minus
    the OD immediately before) meets or exceeds min_od_gain.

    This handles three curve types correctly:
    - Monophasic (one growth phase): returns the start of that phase.
    - Biphasic with small initial burst then main growth: skips the initial
      burst (OD gain too small) and returns the main phase onset.
    - Already growing at t=0 with no later growth (e.g. no antibiotic):
      the first and only significant run starts immediately → lag ≈ 0 h, so
      the "lag phase only" plot contains almost no data (correct — no lag).

    Algorithm
    ---------
    1. Smooth OD with rolling median (window=3, centred).
    2. Compute slope of ln(OD) via np.gradient; smooth with rolling mean (window=3).
    3. Collect all consecutive above-threshold runs as (t_start, t_end) pairs.
    4. Merge runs whose inter-run gap is < min_gap h (removes brief within-phase
       dips caused by noise without merging genuinely separate growth phases).
    5. Keep only runs whose OD gain ≥ min_od_gain (drops noise bursts that
       barely move the OD).
    6. Among kept runs, pick the one with the LARGEST OD gain — this is the
       main growth phase.  For high-stress biphasic curves the main adaptive
       burst has a larger OD gain than the small overnight-inoculum burst.
       For no-stress curves the first (only) burst has the largest gain, so
       lag ≈ 0 h.
    7. Linearly interpolate the threshold crossing at the start of that run.

    Parameters
    ----------
    g           : DataFrame with columns 'time' and 'value'.
    threshold   : growth-rate threshold in h⁻¹ (default 0.1).
    min_gap     : minimum inter-run gap (h) that separates distinct phases
                  (default 4.0 h).
    min_od_gain : minimum OD rise during a run for it to count as a real
                  growth phase (default 0.1 OD units).

    Returns
    -------
    pd.Series with a single field:
        lag  – interpolated time (h) at which the main growth phase begins.
               NaN if no significant growth phase is found.
    """
    nan_result = pd.Series({"lag": float("nan")})

    g      = g.sort_values("time")
    smooth = g.set_index("time")["value"].rolling(3, center=True, min_periods=1).median()
    log_od = np.log(smooth.clip(lower=1e-4))
    t      = log_od.index.values
    slope  = pd.Series(np.gradient(log_od.values, t), index=t)
    slope  = slope.rolling(3, center=True, min_periods=1).mean()

    # ── collect (t_start, t_end) for every above-threshold run ───────────────
    above     = slope >= threshold
    runs      = []
    in_run    = False
    run_start = None
    prev_t    = None
    for ti, ab in zip(above.index, above.values):
        if ab and not in_run:
            in_run    = True
            run_start = ti
        elif not ab and in_run:
            in_run = False
            runs.append([run_start, prev_t])
        prev_t = ti
    if in_run:
        runs.append([run_start, prev_t])

    if not runs:
        return nan_result

    # ── merge runs whose gap is < min_gap ────────────────────────────────────
    merged = [runs[0]]
    for start, end in runs[1:]:
        if start - merged[-1][1] < min_gap:
            merged[-1][1] = end
        else:
            merged.append([start, end])

    # ── keep only runs with OD gain ≥ min_od_gain; track gain for ranking ─────
    significant = []
    for run_start, run_end in merged:
        pre   = smooth[smooth.index < run_start]
        od_before = float(pre.iloc[-1]) if not pre.empty else float(smooth.iloc[0])
        in_r  = smooth[(smooth.index >= run_start) & (smooth.index <= run_end)]
        od_gain = float(in_r.max()) - od_before if not in_r.empty else 0.0
        if od_gain >= min_od_gain:
            significant.append([run_start, run_end, od_gain])

    if not significant:
        return nan_result

    # ── interpolate start of the run with the LARGEST OD gain ────────────────
    # Largest-gain = main growth phase regardless of order:
    #   - high-stress biphasic: initial burst (small gain) + main adaptive growth
    #     (large gain) → main growth wins
    #   - low-stress biphasic: first big burst is the main growth; any secondary
    #     blip has smaller gain → first burst wins and lag ≈ 0
    best = max(significant, key=lambda x: x[2])
    t1   = best[0]
    before = slope[(slope < threshold) & (slope.index < t1)]

    if before.empty:
        return pd.Series({"lag": max(0.0, float(t1))})

    t0  = before.index[-1]
    lag = float(t0) + (threshold - float(slope[t0])) / \
          (float(slope[t1]) - float(slope[t0])) * (float(t1) - float(t0))
    return pd.Series({"lag": max(0.0, lag)})
