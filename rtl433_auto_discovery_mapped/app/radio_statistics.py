"""Empirische Hinweise, keine Senderzuordnung / Empirical evidence, no sender assignment."""

from collections import deque
from dataclasses import dataclass
import json
from statistics import median

from device_inventory import encoded, identity
from period_tracks import assess_tracks


HISTORY = 128
PAIR_WINDOW_NS = 100_000_000
MIN_PAIRS = 3
LACROSSE_PROTOCOLS = {"LaCrosse-TX29IT": 76, "LaCrosse-TX35DTHIT": 75}
COMPARABLE = ("temperature_C", "humidity", "battery_ok", "newbattery", "mic",
              "channel", "type", "subtype", "time")


@dataclass(frozen=True)
class Observation:
    received_ns: int
    values: dict


def comparable_values(payload):
    return {key: payload[key] for key in COMPARABLE if key in payload}


def compatible(left, right):
    if any(type(values.get("temperature_C")) not in (int, float) for values in (left, right)):
        return False
    if left.get("temperature_C") != right.get("temperature_C"):
        return False
    return all(left[key] == right[key] for key in left.keys() & right.keys())


def pair_offsets(first, second):
    # Jede Beobachtung höchstens einmal paaren; keine Zwischenräume auffüllen.
    # Pair observations at most once; never fill in missing receptions.
    other_index = 0
    second = list(second)
    offsets = []
    for left in first:
        while other_index < len(second) and second[other_index].received_ns < left.received_ns - PAIR_WINDOW_NS:
            other_index += 1
        for index in range(other_index, len(second)):
            right = second[index]
            delta = right.received_ns - left.received_ns
            if delta > PAIR_WINDOW_NS:
                break
            if compatible(left.values, right.values):
                offsets.append(abs(delta))
                other_index = index + 1
                break
    return offsets


def interval_summary(history):
    gaps = [
        right.received_ns - left.received_ns
        for left, right in zip(history, list(history)[1:])
        if right.received_ns > left.received_ns
    ]
    if not gaps:
        return None
    typical = median(gaps)
    return {
        "sample_count": len(gaps),
        "median_seconds": round(typical / 1e9, 6),
        "median_deviation_seconds": round(median(abs(gap - typical) for gap in gaps) / 1e9, 6),
        "minimum_seconds": round(min(gaps) / 1e9, 6),
        "maximum_seconds": round(max(gaps) / 1e9, 6),
        "near_repeat_candidates": sum(
            0 <= right.received_ns - left.received_ns <= PAIR_WINDOW_NS
            and compatible({k: v for k, v in left.values.items() if k != "time"},
                           {k: v for k, v in right.values.items() if k != "time"})
            for left, right in zip(history, list(history)[1:])
        ),
    }


class RadioStatistics:
    """Begrenzte Zeitreihe je Schlüssel / Bounded history per key."""

    def __init__(self):
        self.histories = {}
        self.groups = {}

    def observe(self, topic, payload, received_ns):
        if not isinstance(payload.get("model"), str) or type(payload.get("id")) not in (int, str):
            return
        selector = identity(topic, payload)
        key = encoded(selector)
        history = self.histories.setdefault(key, deque(maxlen=HISTORY))
        if history and received_ns < history[-1].received_ns:
            return
        history.append(Observation(received_ns, comparable_values(payload)))
        model = payload["model"]
        if (model in LACROSSE_PROTOCOLS and type(payload["id"]) is int
                and payload.get("protocol", LACROSSE_PROTOCOLS[model]) == LACROSSE_PROTOCOLS[model]):
            group = self.groups.setdefault((topic, payload["id"]), {})
            group.setdefault(model, set()).add(key)

    def collision(self, selector, expected_interval, interval_tolerance=None):
        history = self.histories.get(encoded(selector), ())
        return assess_tracks(history, expected_interval, interval_tolerance)

    def report(self, selector):
        key = encoded(selector)
        history = self.histories.get(key)
        if not history:
            return {}
        intervals = interval_summary(history)
        model = selector["model"]
        candidates = []
        if model in LACROSSE_PROTOCOLS:
            group = self.groups.get((selector["topic"], selector["id"]), {})
            if key in group.get(model, ()):
                for peer_model, peer_keys in sorted(group.items()):
                    if peer_model == model:
                        continue
                    for peer_key in sorted(peer_keys):
                        peer = self.histories[peer_key]
                        offsets = pair_offsets(history, peer) if key < peer_key else pair_offsets(peer, history)
                        if len(offsets) >= MIN_PAIRS and 2 * len(offsets) >= max(len(history), len(peer)):
                            candidates.append({
                                "peer": json.loads(peer_key),
                                "paired_receptions": len(offsets),
                                "sample_sizes": sorted((len(history), len(peer))),
                                "median_offset_seconds": round(median(offsets) / 1e9, 6),
                                "window_seconds": PAIR_WINDOW_NS / 1e9,
                            })
        return {"reception_intervals": intervals, "possible_dual_decodes": candidates}


def analyze_jsonl(path, expected_interval=None, interval_tolerance=None):
    """Diagnoseformat von AP 2 oder monotonen Mitschnitt auswerten / Read either capture format."""

    statistics = RadioStatistics()
    identities = {}
    timebase = None
    observations = 0
    with open(path, encoding="utf-8") as capture:
        for line in capture:
            row = json.loads(line)
            if row.get("retained") or row.get("mqtt_dup") or not isinstance(row.get("payload"), dict):
                continue
            payload = row["payload"]
            if not isinstance(payload.get("model"), str) or type(payload.get("id")) not in (int, str):
                continue
            selector = identity(row["topic"], payload)
            clock = "received_at_monotonic_ns" if "received_at_monotonic_ns" in row else "received_at_unix_ns"
            if timebase is not None and timebase != clock:
                raise ValueError("Gemischte Zeitbasis / mixed timebases")
            timebase = clock
            identities[encoded(selector)] = selector
            statistics.observe(row["topic"], payload, row[clock])
            observations += 1
    devices = []
    for selector in identities.values():
        row = {"identity": selector, **statistics.report(selector)}
        if expected_interval is not None:
            row["collision"] = statistics.collision(selector, expected_interval, interval_tolerance)
        devices.append(row)
    return {"timebase": timebase, "observations": observations, "devices": devices}


def aggregate_report(report):
    """Statistik ohne Funk-IDs oder Nutzdaten / Summary without radio IDs or payloads."""
    models = {}
    seen_pairs = set()
    for row in report["devices"]:
        selector = row["identity"]
        model = selector["model"]
        summary = models.setdefault(model, {"streams": 0, "arrival_medians_seconds": []})
        summary["streams"] += 1
        intervals = row.get("reception_intervals")
        if intervals and intervals["sample_count"] >= 4:
            summary["arrival_medians_seconds"].append(intervals["median_seconds"])
        if "collision" in row:
            summary.setdefault("collision_assessments", []).append(row["collision"])
        for candidate in row.get("possible_dual_decodes", []):
            pair = tuple(sorted((encoded(selector), encoded(candidate["peer"]))))
            if pair in seen_pairs:
                continue
            seen_pairs.add(pair)
            summary.setdefault("paired_samples", []).append({
                key: value for key, value in candidate.items() if key != "peer"
            })
    return {"timebase": report["timebase"], "observations": report["observations"], "models": models}


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("jsonl")
    parser.add_argument("--aggregate", action="store_true", help="Übersicht ohne Funk-IDs / summary without radio IDs")
    parser.add_argument("--expected-interval", type=float, help="Referenzperiode in Sekunden / reference period in seconds")
    parser.add_argument("--interval-tolerance", type=float, help="Phasentoleranz in Sekunden / phase tolerance in seconds")
    args = parser.parse_args()
    report = analyze_jsonl(args.jsonl, args.expected_interval, args.interval_tolerance)
    print(json.dumps(aggregate_report(report) if args.aggregate else report, indent=2))
