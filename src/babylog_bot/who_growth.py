from __future__ import annotations

# Lightweight approximation tables (median and SD in kg) by age in days.
# Kept intentionally simple for resilient offline usage.
WHO_WEIGHT_REF = {
    "male": {
        0: (3.3, 0.5),
        30: (4.5, 0.6),
        60: (5.6, 0.65),
        90: (6.4, 0.7),
        120: (7.0, 0.75),
        180: (7.9, 0.8),
        270: (8.9, 0.85),
        365: (9.6, 0.9),
    },
    "female": {
        0: (3.2, 0.45),
        30: (4.2, 0.55),
        60: (5.1, 0.6),
        90: (5.8, 0.65),
        120: (6.4, 0.7),
        180: (7.3, 0.75),
        270: (8.2, 0.8),
        365: (8.9, 0.85),
    },
}


def zscore_and_percentile(weight_kg: float, sex: str, age_days: int) -> tuple[float, int]:
    sex_key = "female" if sex.lower().startswith("f") else "male"
    median, sd = _interp_params(WHO_WEIGHT_REF[sex_key], age_days)
    z = (weight_kg - median) / sd if sd else 0.0
    percentile = int(max(1, min(99, round(50 + z * 34))))
    return round(z, 2), percentile


def _interp_params(curve: dict[int, tuple[float, float]], age_days: int) -> tuple[float, float]:
    points = sorted(curve.keys())
    if age_days <= points[0]:
        return curve[points[0]]
    if age_days >= points[-1]:
        return curve[points[-1]]
    for i in range(len(points) - 1):
        lo, hi = points[i], points[i + 1]
        if lo <= age_days <= hi:
            ratio = (age_days - lo) / (hi - lo)
            lo_m, lo_sd = curve[lo]
            hi_m, hi_sd = curve[hi]
            return lo_m + (hi_m - lo_m) * ratio, lo_sd + (hi_sd - lo_sd) * ratio
    return curve[points[-1]]
