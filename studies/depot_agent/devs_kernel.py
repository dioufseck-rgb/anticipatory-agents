"""A small DEVS kernel (Parallel DEVS). Standard library only.

An atomic model holds state. `time_advance()` says how long it stays in that state
if nothing arrives. When that time is up, `output()` is collected and `internal()`
is taken. When inputs arrive first, `external(elapsed, inputs)` is taken. When both
happen at the same instant, `confluent(inputs)` is taken.

A coupled model connects components. It behaves as a component, so coupled models
can contain coupled models.

    class Server(Atomic):
        def __init__(self, name, service):
            super().__init__(name)
            self.service, self.queue, self.left = service, [], INF
        def time_advance(self):
            return self.left
        def output(self):
            return {'done': self.queue[0]}
        def internal(self):
            self.queue.pop(0)
            self.left = self.service if self.queue else INF
        def external(self, elapsed, inputs):
            if self.queue:
                self.left -= elapsed
            self.queue += inputs['job']
            if self.left == INF:
                self.left = self.service

    shop = Coupled('shop', [source, server], [
        (source, 'job', server, 'job'),        # component to component
        (server, 'done', None, 'done'),        # None is the coupled model's own boundary
    ])
    outputs = simulate(shop, until=100)        # [(time, port, value), ...]

The kernel knows nothing about any particular system. Keep the experiment (inputs,
replications, measures) outside the model.
"""
INF = float('inf')


class Atomic:
    def __init__(self, name):
        self.name = name

    def time_advance(self):
        """Time until the next internal transition if no input arrives. INF means wait."""
        return INF

    def output(self):
        """{port: value}, collected just before an internal transition."""
        return {}

    def internal(self):
        """Change state when the time advance is up."""

    def external(self, elapsed, inputs):
        """Change state on input. `elapsed` is the time since the last transition;
        `inputs` is {port: [values]}."""

    def confluent(self, inputs):
        """Both at once. By default the internal transition is taken first."""
        self.internal()
        self.external(0.0, inputs)


class Coupled:
    def __init__(self, name, components, couplings=()):
        """`couplings` holds (source, out_port, target, in_port). A source or target of
        None stands for this coupled model's own input or output port."""
        self.name, self.components, self.couplings = name, list(components), list(couplings)
        names = [c.name for c in self.components]
        if len(set(names)) != len(names):
            raise ValueError(f'{name}: component names must differ')
        for source, _, target, _ in self.couplings:
            for end in (source, target):
                if end is not None and not any(end is c for c in self.components):
                    raise ValueError(f'{name}: a coupling names a model that is not a component')
            if source is None and target is None:
                raise ValueError(f'{name}: a coupling must touch a component')


def _atomics(model):
    if isinstance(model, Atomic):
        return [model]
    return [a for c in model.components for a in _atomics(c)]


def _edges(model, found):
    """Directed edges between (model, side, port) points, for every coupled model."""
    if isinstance(model, Coupled):
        for source, out_port, target, in_port in model.couplings:
            start = (id(model), 'in', out_port) if source is None else (id(source), 'out', out_port)
            end = (id(model), 'out', in_port) if target is None else (id(target), 'in', in_port)
            found.setdefault(start, []).append(end)
        for c in model.components:
            _edges(c, found)
    return found


def simulate(model, until=INF, inputs=(), trace=None, max_steps=10_000_000):
    """Run `model` from time 0 up to and including `until`.

    `inputs` holds (time, port, value) applied to the model's own input ports.
    Returns the (time, port, value) that reach the model's own output ports.
    If `trace` is a list, every atomic output is appended as (time, name, port, value).
    """
    atomics, edges, by_id = _atomics(model), _edges(model, {}), {}
    for a in atomics:
        if id(a) in by_id:
            raise ValueError(f'{a.name} appears twice')
        by_id[id(a)] = a
    top, routes = id(model), {}

    def reach(point):
        """Atomic inputs and top-level outputs fed by a point."""
        if point not in routes:
            found, stack, seen = [], [point], set()
            while stack:
                p = stack.pop()
                if p in seen:
                    continue
                seen.add(p)
                if p[1] == 'in' and p[0] in by_id:
                    found.append((by_id[p[0]], p[2]))
                elif p[1] == 'out' and p[0] == top:
                    found.append((None, p[2]))
                else:
                    stack.extend(reversed(edges.get(p, [])))
            routes[point] = found
        return routes[point]

    def advance(a):
        ta = a.time_advance()
        if not ta >= 0:
            raise ValueError(f'{a.name}: time advance {ta!r} is not a time')
        return ta

    last = {id(a): 0.0 for a in atomics}
    due = {id(a): advance(a) for a in atomics}
    waiting = sorted(inputs, key=lambda item: item[0])
    if waiting and waiting[0][0] < 0:
        raise ValueError('inputs cannot arrive before time 0')
    produced, taken = [], 0
    for _ in range(max_steps):
        now = min(min(due.values(), default=INF), waiting[taken][0] if taken < len(waiting) else INF)
        if now == INF or now > until:
            return produced
        imminent = [a for a in atomics if due[id(a)] == now]
        bags = {}

        def deliver(point, value, direct=None):
            targets = [(direct, point[2])] if direct is not None else reach(point)
            for target, port in targets:
                if target is None:
                    produced.append((now, port, value))
                else:
                    bags.setdefault(id(target), {}).setdefault(port, []).append(value)

        for a in imminent:
            for port, value in (a.output() or {}).items():
                if trace is not None:
                    trace.append((now, a.name, port, value))
                if a is model:
                    produced.append((now, port, value))
                else:
                    deliver((id(a), 'out', port), value)
        while taken < len(waiting) and waiting[taken][0] == now:
            _, port, value = waiting[taken]
            taken += 1
            deliver((top, 'in', port), value, direct=model if isinstance(model, Atomic) else None)
        for a in atomics:
            bag, is_due = bags.get(id(a)), due[id(a)] == now
            if not bag and not is_due:
                continue
            if bag and is_due:
                a.confluent(bag)
            elif is_due:
                a.internal()
            else:
                a.external(now - last[id(a)], bag)
            last[id(a)], due[id(a)] = now, now + advance(a)
    raise RuntimeError(f'more than {max_steps} steps; a model may be looping without advancing time')
