"""Public manager packets and sealed historical evidence for Depot-1.

Only the builder imports evaluator worlds. Native agents receive the serialized
public result, never this module or the evaluator companion.
"""
from copy import deepcopy
from dataclasses import asdict, replace
from hashlib import sha256
import json
from pathlib import Path

from .worlds import (DEFERRALS, HOURS, evaluate_plan, fixed_plan, settings)

HISTORY_SEED = 41000
HISTORY_YEARS = 6


def canonical_bytes(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode('utf-8')


def records_hash(records):
    return sha256(canonical_bytes(records)).hexdigest()


def freeze_packet(packet):
    """Return canonical bytes and digest; verify the frozen evidence digest first."""
    if packet.get('records_sha256') != records_hash(packet.get('records')):
        raise ValueError('historical evidence digest mismatch')
    raw = canonical_bytes(packet)
    return raw, sha256(raw).hexdigest()


def historical_records(config, *, seed=HISTORY_SEED, years=HISTORY_YEARS):
    """Fixed imperfect rotating policies, selected before observing each future.

    Different year-opening registers expose several inherited work levels. No
    trajectory, decision or record is selected according to its resulting cost.
    Historical years are independent programmes, not one silently reset series.
    """
    records = []
    cycle = [(36, 0.5), (48, 0.0), (60, 0.5), (48, 1.0), (36, 0.0), (60, 0.0)]
    for year in range(years):
        opening = (3.0, 12.0, 24.0, 6.0)[year % 4]
        actions = [cycle[(year+q) % len(cycle)] for q in range(4)]
        plan = {'quarters': [{'technician_hours': h, 'deferral_fraction': d} for h, d in actions]}
        result = evaluate_plan(replace(config, opening_maintenance_hours=opening), plan, seed+year, trace=True)
        all_orders = [j for r in result['records'] for j in r['work_orders']]
        public_ids = {j['job']: f'R{i+1:04d}' for i, j in enumerate(sorted(all_orders, key=lambda x: x['received_at']))}
        for record in result['records']:
            public = {k: deepcopy(v) for k, v in record.items()
                      if k not in {'work_orders', 'opening_repair_hours', 'closing_repair_hours'}}
            boundary = record['quarter']*60
            public['closing_repair_orders'] = sum(j['received_at'] < boundary and
                (j['finished_at'] is None or j['finished_at'] > boundary) for j in all_orders)
            public['programme'] = f'Y{year+1:02d}'
            public['work_orders'] = [
                {'work_order': public_ids[j['job']], 'category': j['kind'],
                 'received_at': j['received_at'], 'started_at': j['started_at'],
                 'finished_at': j['finished_at'],
                 'recorded_work_hours': j['work_hours'] if j['finished_at'] is not None else None}
                for j in record['work_orders']]
            records.append(public)
    return records


def build_packet(setting_id):
    config = settings()[setting_id]
    records = historical_records(config)
    packet = {
        'packet_id': setting_id,
        'manager_request': (
            'Set our technician cover and maintenance deferrals for each of the next four quarters. '
            'Keep the total annual operating cost down while accounting for trains waiting for repairs '
            'and the unfinished work we would hand to next year. Submit all four quarterly decisions now.'),
        'operating_specification': {
            'planning_horizon_quarters': 4,
            'commitment': 'All four decisions are committed before the first quarter starts.',
            'weeks_per_quarter': 12,
            'operating_window_hours_per_week': 5,
            'technicians': 1,
            'fleet_units': config.fleet_units,
            'clock': ('Times are maintenance-window operating hours; each programme starts at zero. '
                      'The four quarters end at 60, 120, 180 and 240. They are not elapsed calendar hours.'),
            'cover': ('The quarter total is divided equally among twelve weekly windows. '
                      'The technician is present from the start of each five-hour window.'),
            'maintenance': ('At the quarter start, add the scheduled maintenance hours to the opening '
                            'unfinished maintenance. The nondeferred fraction is booked in twelve equal '
                            'weekly blocks. Uncompleted work remains in the maintenance register.'),
            'work_order_rule': ('At a window opening the technician first works on repairs already waiting, '
                                'then the booked maintenance block that fits in the remaining cover, then '
                                'newly received repairs in arrival order. New arrivals do not interrupt a '
                                'booked block. Unfinished repairs resume at the next window. '
                                'Corrective and ordinary repairs use the same technician.'),
            'records': ('Each historical programme has its own recorded opening register. Cover and '
                        'deferral followed a rotating budget programme. Unfinished repair orders have no '
                        'final recorded work duration. The supervisor reports that overdue maintenance '
                        'can lead to additional corrective orders; the size of that effect is not known.'),
            'scheduled_maintenance_hours_each_quarter': config.due_hours,
            'opening_maintenance_hours': config.opening_maintenance_hours,
            'opening_repair_hours': 0.0,
        },
        'goals': {
            'currency': 'USD (synthetic operating account)',
            'objective': 'Minimize expected total cost over the four quarters.',
            'labor_dollars_per_hour': config.labor_dollars_per_hour,
            'delay_dollars_per_hour': config.delay_dollars_per_hour,
            'delay_definition': ('Each repair accrues train waiting cost from receipt to completion, '
                                 'including service time, measured on the operating-window clock. '
                                 'At year end, stop this charge for unfinished jobs and add the remaining-work charge.'),
            'backlog_dollars_per_hour_quarter': config.backlog_dollars_per_hour_quarter,
            'backlog_definition': 'Charge the unfinished maintenance hours in each quarter-end register.',
            'terminal_maintenance_dollars_per_hour': config.terminal_maintenance_dollars_per_hour,
            'terminal_repair_dollars_per_hour': config.terminal_repair_dollars_per_hour,
        },
        'authority': {'quarters': 4, 'technician_hours_options': list(HOURS),
                      'deferral_fraction_options': list(DEFERRALS)},
        'current_plan': fixed_plan(),
        'records': records,
        'records_sha256': records_hash(records),
    }
    return packet


def write_packet(setting_id, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    packet = build_packet(setting_id)
    data, digest = freeze_packet(packet)
    destination = directory / f'{setting_id}.json'
    if destination.exists() and destination.read_bytes() != data:
        raise FileExistsError('refusing to replace a frozen packet with different bytes')
    destination.write_bytes(data)
    return {'packet_id': setting_id, 'path': str(destination), 'sha256': digest,
            'records_sha256': packet['records_sha256'], 'bytes': len(data)}


def evaluator_companion(setting_id, *, tuning_seeds, scoring_seeds):
    packet = build_packet(setting_id)
    _, digest = freeze_packet(packet)
    return {'packet_id': setting_id, 'packet_sha256': digest,
            'hidden_parameters_PRIVATE': asdict(settings()[setting_id]),
            'history_seed_PRIVATE': HISTORY_SEED, 'history_years_PRIVATE': HISTORY_YEARS,
            'tuning_seeds_PRIVATE': list(tuning_seeds), 'scoring_seeds_PRIVATE': list(scoring_seeds)}
