"""Zeitspuren als Hypothese, keine Senderzuordnung / Tracks as hypotheses only."""

import math
from statistics import median


MIN_TRACK_POINTS = 3
MIN_SINGLE_POINTS = 5
MIN_PHASE_DISTANCE_FACTOR = 4
REPEAT_WINDOW_NS = 100_000_000


def reference_settings(period, tolerance):
    """Prüfbare Referenz in Nanosekunden / Validated reference in nanoseconds."""
    if type(period) not in (int, float) or not 1 <= period <= 86400:
        raise ValueError("Sollperiode: 1–86400 s / expected interval: 1–86400 s")
    if tolerance is None:
        tolerance = min(0.25, 0.03 * period)
    if type(tolerance) not in (int, float) or not math.isfinite(tolerance) or not 0 < tolerance < period / 8:
        raise ValueError("Toleranz: > 0 und < Periode/8 / tolerance: > 0 and < period/8")
    period_ns, tolerance_ns = round(period * 1e9), round(tolerance * 1e9)
    if tolerance_ns < 1:
        raise ValueError("Toleranz ist zu klein / tolerance is too small")
    return period_ns, tolerance_ns


def _distance(value, center, period):
    return (value - center + period // 2) % period - period // 2


def _track(points, phase, period, tolerance):
    # Pro rechnerischem Zyklus nur den zeitlich nächsten Empfang verwenden.
    # Use only the closest reception in each inferred cycle.
    cycles = {}
    for value in points:
        offset = _distance(value, phase, period)
        if abs(offset) <= tolerance:
            cycle = (value - phase - offset) // period
            if cycle not in cycles or abs(offset) < abs(cycles[cycle][1]):
                cycles[cycle] = (value, offset)
    return list(cycles.values())


def _best_track(points, period, tolerance):
    best_phase = 0
    best_members = []
    best_rank = (0, 0)
    for value in points:
        phase = value % period
        nearby = [
            offset for point in points
            if abs(offset := _distance(point, phase, period)) <= 2 * tolerance
        ]
        for center in (phase, (phase + round(median(nearby))) % period):
            members = _track(points, center, period, tolerance)
            rank = (len(members), -sum(abs(offset) for _, offset in members))
            if rank > best_rank:
                best_phase, best_members, best_rank = center, members, rank
    return best_phase, best_members


def _describe(phase, points):
    return {
        "phase_seconds_from_window_start": round(phase / 1e9, 6),
        "receptions": len(points),
        "median_residual_seconds": round(median(abs(offset) for _, offset in points) / 1e9, 6),
    }


def assess_tracks(observations, expected_interval, interval_tolerance=None):
    """Eine bekannte Sollperiode gegen geordnete Empfänge prüfen / Test known period against arrivals."""
    if expected_interval is None:
        return {"result": "no_reference"}
    period, tolerance = reference_settings(expected_interval, interval_tolerance)
    points = []
    repeats = 0
    repeat_window = min(REPEAT_WINDOW_NS, period // 20)
    for sample in observations:
        if points and sample.received_ns - points[-1].received_ns <= repeat_window:
            # Gleiche Nutzwerte sind nur bei sehr engem Zeitbezug ein Wiederholungshinweis.
            # Equal readings alone are not duplicate evidence; require close arrival as well.
            left, right = points[-1].values, sample.values
            left_values = {k: v for k, v in left.items() if k != "time"}
            right_values = {k: v for k, v in right.items() if k != "time"}
            if "temperature_C" in left_values and left_values == right_values:
                repeats += 1
                continue
        points.append(sample)
    outcome = {
        "result": "insufficient_data",
        "expected_interval_seconds": period / 1e9,
        "tolerance_seconds": tolerance / 1e9,
        "considered_receptions": len(points),
        "near_repeat_hints": repeats,
    }
    if len(points) < MIN_SINGLE_POINTS or points[-1].received_ns - points[0].received_ns < 2 * period:
        return outcome
    origin = points[0].received_ns
    times = [point.received_ns - origin for point in points]
    phase, primary = _best_track(times, period, tolerance)
    first_set = {value for value, _ in primary}
    if len(primary) == len(times):
        outcome.update(result="one_track_compatible", coverage=1.0, tracks=[_describe(phase, primary)])
        return outcome

    unexplained = [value for value in times if value not in first_set]
    other_phase, secondary = _best_track(unexplained, period, tolerance)
    coverage = (len(primary) + len(secondary)) / len(times)
    outcome.update(result="unresolved", coverage=round(coverage, 3))
    if min(len(primary), len(secondary)) < MIN_TRACK_POINTS:
        return outcome
    separation = abs(_distance(other_phase, phase, period))
    if separation <= max(MIN_PHASE_DISTANCE_FACTOR * tolerance, repeat_window):
        return outcome
    first_range = (min(first_set), max(first_set))
    second_set = {value for value, _ in secondary}
    second_range = (min(second_set), max(second_set))
    overlap = max(
        sum(second_range[0] <= value <= second_range[1] for value in first_set),
        sum(first_range[0] <= value <= first_range[1] for value in second_set),
    )
    # Ein zeitlicher Phasensprung ohne gleichzeitig aktive Spuren ist kein Zweispurbefund.
    # A phase shift without coexisting tracks is not evidence of two streams.
    if overlap < MIN_TRACK_POINTS or coverage < 0.9:
        return outcome
    outcome.update(
        result="multiple_tracks_plausible",
        tracks=sorted((_describe(phase, primary), _describe(other_phase, secondary)),
                      key=lambda track: track["phase_seconds_from_window_start"]),
        phase_separation_seconds=round(separation / 1e9, 6),
    )
    return outcome
