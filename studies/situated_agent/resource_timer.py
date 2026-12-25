"""Supplied algebraic B2 alarm: no rollout, simulator, or private world input.

The alarm matches the *legal-action-set* milestone used by the native model
timer, under B2's fixed mechanism and no additional interventions. It computes
resource availability directly, including the final disappearance of ``wait``.
This is deliberately a strong simple comparator, not a learned timer or an
optimal timing policy. A currently legal action is not a new future opportunity.

An unresolved first inspection is an information barrier. Its alarm is its
actual completion time, not completion minus deliberation delay. For a known
deterministic milestone the returned alarm can be at or before snapshot.now;
the caller owns expired-alarm recovery, exactly as for the native timer.
"""
from math import inf, isfinite


def resource_alarm(state, observed, delay):
    """Return an absolute alarm time, or None if no legal set change remains.

    Inputs are a public B2 snapshot, previously observed first-inspection
    results, and the supplied nonnegative deliberation delay. No world outcomes
    or random seed are accepted. Inputs are never mutated.

    Besides newly available starts/inspections, the native comparison counts
    removal of ``wait`` when the last autonomous event occurs. Including that
    boundary makes the two timer semantics comparable even when an action is
    already legal. This does not imply that the boundary is worth attending.
    """
    now = state['now']
    if (type(now) not in (int, float) or not isfinite(now) or now < 0 or
            type(delay) not in (int, float) or not isfinite(delay) or delay < 0):
        raise ValueError('clock and delay must be finite and nonnegative')
    jobs, machines = state['jobs'], state['machines']
    if not isinstance(observed, dict) or not set(observed) <= set(jobs):
        raise ValueError('observations must refer to declared jobs')
    if any(result not in ('pass', 'fail') for result in observed.values()):
        raise ValueError('unknown inspection result')

    technician_free = now
    idle_times, inspection_ready, events, barriers = [], [], [], []
    occupied = set(state['done']) | {m['job'] for m in machines}
    for machine in machines:
        phase, job, end = machine['phase'], machine['job'], machine['end']
        if phase == 'idle':
            idle_times.append(now)
            continue
        if phase == 'await_inspection':
            inspection_ready.append(now)
            continue
        if phase not in ('setup', 'process', 'rework', 'inspect'):
            raise ValueError('unknown B2 phase')
        if type(end) not in (int, float) or not isfinite(end) or end <= now:
            raise ValueError('active commitment must end strictly in the future')
        events.append(end)
        if phase in ('setup', 'inspect'):
            technician_free = max(technician_free, end)
        if phase == 'setup':
            ready = end + jobs[job]['process']
            inspection_ready.append(ready)
            events.append(ready)
        elif phase in ('process', 'rework'):
            inspection_ready.append(end)
        elif machine['inspections'] == 0 and job not in observed:
            barriers.append(end)
        elif machine['inspections'] == 0 and observed[job] == 'fail':
            ready = end + jobs[job]['rework']
            inspection_ready.append(ready)
            events.append(ready)
        else:
            # Second inspections pass by the declared B2 mechanism; an
            # explicitly known first pass likewise releases its machine.
            idle_times.append(end)

    opportunities = [max(ready, technician_free) for ready in inspection_ready]
    earliest_idle = min(idle_times, default=inf)
    for job, params in jobs.items():
        if job in occupied:
            continue
        release = params['release']
        if release > now:
            events.append(release)
        if earliest_idle != inf:
            opportunities.append(max(release, earliest_idle, technician_free))

    # Under no new intervention, technician occupancy can only end, machines
    # can only become idle/ready, and unreleased jobs can only become available.
    # Thus legal operations are added monotonically. The sole removal is wait.
    future = [at for at in opportunities if at > now]
    if events:
        future.append(max(events))
    milestone = min(future, default=inf)
    barrier = min(barriers, default=inf)
    if barrier <= milestone and barrier != inf:
        return barrier
    return None if milestone == inf else milestone - delay
