# L1 builder interface — stable B2 mechanism

Use the workshop mechanism description in `studies/workshop_b2/public_contract.md` for semantics. This interface supersedes its function-only entry point for L1. It is a proposed builder prompt, not evidence of a completed construction trial.

Return a standalone Python module defining `Workshop`, a subclass of `pypdevs.DEVS.AtomicDEVS`, with constructor `(snapshot, action, until, outcomes)`. Allowed dependencies are Python standard-library modules and PythonPDEVS. Do not import repository references, solvers, oracles, or evaluation data. No network, filesystem writes, subprocesses, or environment-variable access. Execution is trusted native Python, so source review must check these restrictions before importing the module.

The constructor must copy inputs and initialize:

```python
self.state = {'plant': copied_snapshot, 'pending': action, 'finished': False}
```

`plant` uses the public B2 snapshot schema. `pending` becomes None when the intervention has been applied. `finished` becomes True after all events through the requested `until` have been handled. The wrapper restores absolute plant time at every call; simulator elapsed time begins at zero for this snapshot. `timeAdvance` returns the relative delay to the next transition, zero for a pending intervention, and infinity after the observation barrier. `outputFnc` returns an empty dictionary for this autonomous atomic interface. A call with no intervention must continue active commitments without restarting them. Illegal interventions raise ValueError without mutating the caller's snapshot.

Derive each action's legality, resource acquisition, phase change, and completion inside transitions. Do not precompute a future schedule and replay it through the simulator. Process all simultaneous physical completions before returning the snapshot. Inspection outcomes passed into a rehearsal are scenario inputs, not the hidden actual-world stream. Rework follows a failed first inspection; the second inspection passes.

Supply a concise DEVS specification separately: state space, time advance, internal transition, empty external input/output sets in this interface, and simultaneous-event conventions. The source-review record and behavioral admission will be attached by the harness, not self-certified by the builder. The model must support arbitrary valid snapshots and job parameters within the public contract, not only public examples.
