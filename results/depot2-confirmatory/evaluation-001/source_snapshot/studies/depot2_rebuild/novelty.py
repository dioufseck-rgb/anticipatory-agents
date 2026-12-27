"""Evidence-only unfamiliar-job-type check for reconstructed Depot-2.

The check compares a category actually present in an operating record with
categories seen in permitted historical records. Its first alarm is at the
first recorded appearance, not the unobserved time the world changed.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Iterable, Mapping
import math


@dataclass(frozen=True)
class TypeAlert:
    job_type: str
    week: int
    job_ids: tuple[int, ...]
    observed_work: tuple[float, ...]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class UnfamiliarTypeCheck:
    """One alarm for each type absent from historical evidence.

    Call only after a completed record is delivered. No simulator parameter,
    random mark, seed or hidden change label is accepted. Known types persist
    across weekly and annual boundaries.
    """
    known_types: set[str] = field(default_factory=set)
    alerts: list[TypeAlert] = field(default_factory=list)
    last_week: int | None = None

    @classmethod
    def from_history(cls, arrivals: Iterable[Mapping[str, Any]]) -> "UnfamiliarTypeCheck":
        return cls({str(job["job_type"]) for job in arrivals})

    def observe(self, week: int, arrivals: Iterable[Mapping[str, Any]]) -> list[TypeAlert]:
        if self.last_week is not None and week <= self.last_week:
            raise ValueError("Completed records must arrive once in increasing week order")
        groups: dict[str, list[Mapping[str, Any]]] = {}
        for job in arrivals:
            category = str(job["job_type"])
            work = float(job["work"])
            if not category or not math.isfinite(work) or work < 0:
                raise ValueError("Invalid public arrival type or work requirement")
            if category not in self.known_types:
                groups.setdefault(category, []).append(job)
        produced = []
        for category, jobs in groups.items():
            alert = TypeAlert(category, int(week), tuple(int(j["id"]) for j in jobs),
                              tuple(float(j["work"]) for j in jobs))
            self.known_types.add(category)
            self.alerts.append(alert)
            produced.append(alert)
        self.last_week = int(week)
        return produced

    def snapshot(self) -> dict[str, Any]:
        return {"known_types": sorted(self.known_types),
                "alerts": [a.to_dict() for a in self.alerts],
                "last_week": self.last_week}

    @classmethod
    def restore(cls, value: Mapping[str, Any]) -> "UnfamiliarTypeCheck":
        result = cls(set(value["known_types"]))
        result.alerts = [TypeAlert(str(a["job_type"]), int(a["week"]),
                                  tuple(a["job_ids"]), tuple(a["observed_work"]))
                         for a in value["alerts"]]
        result.last_week = value["last_week"]
        return result


def category_estimates(records: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Empirical type/work estimates using visible arrivals, including zero weeks.

    No true future share or complete rule list is read. With one observation,
    dispersion is unidentified. A conventional consumer still has a supplied
    structural advantage: it knows how work requirements affect service.
    """
    weeks = 0
    samples: dict[str, list[float]] = {}
    for record in records:
        weeks += 1
        for job in record["arrivals"]:
            samples.setdefault(str(job["job_type"]), []).append(float(job["work"]))
    total = sum(map(len, samples.values()))
    estimates: dict[str, Any] = {}
    for category, values in samples.items():
        n = len(values)
        mean = sum(values) / n
        variance = sum((v - mean) ** 2 for v in values) / (n - 1) if n > 1 else None
        estimates[category] = {
            "n": n, "rate_per_record": n / weeks if weeks else None,
            "share_of_recorded_arrivals": n / total if total else None,
            "work_mean": mean, "work_sample_variance": variance,
            "uncertainty_status": "single observation; dispersion unidentified" if n == 1
                                  else "empirical dispersion; model validity untested",
            "empirical_work_samples": values,
        }
    return {"completed_records": weeks, "arrival_count": total, "categories": estimates}
