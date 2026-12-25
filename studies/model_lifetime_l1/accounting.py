"""Cumulative costs. Dollars, wall seconds, and task loss remain separate."""
from dataclasses import asdict, dataclass
from math import isfinite


@dataclass(frozen=True)
class Charge:
    event_id: str
    stage: str
    operation: int  # 0 = construction/admission, otherwise 1-based
    usd: float = 0
    seconds: float = 0
    reserved_usd: float = 0  # unresolved usage; never count as known spend


class Ledger:
    def __init__(self):
        self.charges = []
        self._ids = set()

    def add(self, charge):
        if charge.event_id in self._ids:
            raise ValueError('duplicate charge')
        if charge.stage not in ('build', 'validation', 'decision', 'monitor', 'repair', 'revalidation'):
            raise ValueError('unknown cost stage')
        if type(charge.operation) is not int or charge.operation < 0:
            raise ValueError('invalid operation')
        if any(not isfinite(x) or x < 0 for x in (charge.usd, charge.seconds, charge.reserved_usd)):
            raise ValueError('invalid charge')
        self._ids.add(charge.event_id)
        self.charges.append(charge)

    def cumulative(self, operations):
        rows = []
        for n in range(1, operations + 1):
            charges = [c for c in self.charges if c.operation <= n]
            usd = sum(c.usd for c in charges)
            rows.append({'operations': n, 'known_usd': usd,
                         'reserved_usd': sum(c.reserved_usd for c in charges),
                         'wall_seconds': sum(c.seconds for c in charges),
                         'known_usd_per_operation': usd / n})
        return rows

    def records(self):
        return [asdict(c) for c in self.charges]


def crossings(direct, assisted):
    """Dollar crossings only; no claim of quality-qualified break-even.

    Reservations or incomplete paired sequences make crossings indeterminate.
    'Sustained' means through observed end, not indefinitely into the future.
    """
    if not direct or len(direct) != len(assisted):
        return {'status': 'incomplete_pairs'}
    if any(a['operations'] != b['operations'] for a, b in zip(direct, assisted)):
        raise ValueError('unaligned operations')
    if any(r['reserved_usd'] for r in direct + assisted):
        return {'status': 'unresolved_usage'}
    wins = [a['known_usd'] < d['known_usd'] for d, a in zip(direct, assisted)]
    first = next((i + 1 for i, win in enumerate(wins) if win), None)
    sustained = next((i + 1 for i, win in enumerate(wins) if win and all(wins[i:])), None)
    return {'status': 'observed' if first else 'not_reached', 'first_operation': first,
            'sustained_through_observed_end': sustained,
            'quality_qualification': 'must be assessed separately'}
