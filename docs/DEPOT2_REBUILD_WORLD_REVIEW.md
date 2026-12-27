# Reconstructed Depot-2: world and archive review

26 December 2026. Read-only review of the numerical implementation after the development freeze. No numerical sources were edited; no provider calls or live stages were run.

## Conclusion

No blocking discrepancy was found between the declared reconstructed depot semantics, the native PythonPDEVS implementation and the separate event engine. This is functional qualification of a synthetic reconstruction. It does not recover or reproduce the unavailable original Depot-2 source, trajectories or reported results, and it is not empirical validation of a real depot.

The original commit identifiers and their unavailability are recorded in `DEPOT2_RECONSTRUCTION.md`. The retained historical reports remain historical evidence. New assumptions and seed pools are explicitly distinguished from them.

## Verification performed

`python -m unittest discover -s tests -p 'test_depot2_rebuild_world.py' -v` passed all 10 tests. These include 520 paired native/reference weeks across no change, workload, capacity, failure and new-type conditions; JSON continuation; retained active ownership across a year boundary; conservation of work; pure time/output functions; input nonmutation; public-log exclusions; and equality of batched forecasts with repeated reference steps.

The current `world.py` and `independent.py` match the source hashes in `results/depot2-rebuild/world-qualification.json`. All six numerical-source hashes in the development freeze also match the files reviewed. The qualification receipt retains the 81-plan deterministic fixture and its $339 deferral witness. That witness establishes only that initial preventive deferral can help in the stated finite fixture, not stochastic policy optimality.

A further 104-week native trajectory used seed 89123, the failure condition and a predetermined action schedule: `(32, 0)` in weeks whose index modulo five is zero or one, otherwise `(48, 4)`. It passed `audit_trajectories.check_frame` at every weekly boundary. Additional direct checks confirmed that newly started preventive jobs never exceeded the authorized quota and every new start occurred within a booked shift. The path contained 55 incidents, 208 preventive starts and 741 checked service starts. This is a correctness diagnostic, not another policy-performance sample or tuning stream.

## Physical and information semantics

Native service completion follows remaining work, productivity and shift boundaries. A closed shift pauses service without releasing the active job. Weekly and year boundaries retain unfinished jobs, ownership, release and due times, remaining work and accumulated cost. New preventive quota governs starts; an existing active commitment can continue with zero quota.

The two engines separately implement dispatch, event progression, lateness integration and failure checks. They intentionally share exogenous tape generation and the serialization vocabulary. Thus agreement checks execution of the same declared stochastic inputs; it cannot independently validate the arrival generator or the scientific appropriateness of the assumed law.

The public observation omits the true law, condition, change timing, random marks and incident-eligibility memory. Stripping that memory at a weekly boundary does not alter next-week eligibility because the restriction is one incident per preventive job per week. The supplied `pm_exposure` statistic embeds the conventional age-hazard structure and must continue to be disclosed as such.

The new job family is represented by a reserved label in an existing schema. Recognition of that label is not schema synthesis or discovery of an unlabelled mechanism. Clearance is absent from the reconstructed law and experiment conditions.

## Scope of the final trajectory auditor

`audit_trajectories.py` independently checks snapshot continuity; authorized actions; immutable job fields; job conservation; nonoverlapping ownership; cumulative work and cost accounting; incident source validity; at most one weekly incident per source; public-key exclusions; and first-visible unfamiliar-type alerts for repaired arms. It also checks expected episode coverage, retained failed prefixes, final summaries, seed separation and frozen source hashes.

The archive audit is not a full independent event replay. In particular, it does not reconstruct each service interval against the shift calendar or independently recompute dispatch priority and preventive-start quota compliance. Those mechanisms are supported by the native/reference tests and the extra direct trajectory checks above. Reports should describe these complementary scopes accurately rather than calling the archive check a proof of every possible physical transition.

The final main-evaluation archive was not complete at the time of this source review. Its all-trajectory audit must pass separately before the final result is reported as verified.
