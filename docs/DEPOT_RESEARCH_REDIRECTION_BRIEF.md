# Agents that model the situations they enter

**Research redirection brief**, 25 December 2026

Repository: `anticipatory-agents`, branch `architecture/situated-agent`, reviewed at `05dd866`

This brief redirects the work from testing separate modeling capabilities to testing one thing: whether an agent can enter an operation, recognize what it needs to foresee, and use simulation to act well. Section 9 separates what is settled from what is proposed.

---

## 1. The problem

When software takes over a manager's job today, a project team studies the work, designs the tools and orchestration, launches the agent, and manages the change. The team's understanding of the operation is built into the agent. When the operation changes, the team returns.

That approach suits stable, high-value operations. It does not suit operations that are numerous, varied or often changing.

> Agents are being placed in changing operations that nobody has modeled for them. How can an agent recognize what it needs to foresee, build a model for that purpose, act on it, and keep it valid as the situation changes?

## 2. The claim

> An agent equipped with the methods of systems science can enter an unfamiliar operation, build and maintain a working model of it, and become competent faster and at lower total cost than an agent engineered for that operation.

The agent arrives knowing **how to model**. It learns the operation itself.

Two other statements support this claim:

- **Motivation:** direct LLM reasoning can be slow and costly in dynamic problems.
- **Means:** an architecture in which the LLM builds and maintains models, and code runs them.

People still set the goals, grant authority and manage the change.

## 3. The contribution

Work on AI and simulation has two halves:

- **AI for simulation:** AI helps to build simulation models.
- **Simulation for AI:** simulation helps an agent to anticipate.

This research closes the loop between them. The agent has the problem, so it builds the model, uses it, and lives with the result.

1. Face a problem.
2. Work out what must be foreseen.
3. Choose and build a suitable model.
4. Use it to anticipate and act.
5. Compare predictions with events.
6. Revise the model, or retire it.

The agent is both the modeler and the model's user. It must set its own experimental frame. The goals remain the principal's.

*To check before writing:* prior work on world models, symbiotic simulation, digital twins, and agents that use simulators as tools.

## 4. The agent

| Job | Done by |
|---|---|
| Understand the problem and the goals | LLM |
| Decide whether a model is needed, and which kind | LLM |
| Build the model from available evidence | LLM |
| Simulate and compare options | Code |
| Choose, when the model applies | Code |
| Detect that predictions and events disagree | Code |
| Diagnose and repair | LLM |
| Decide when the model cannot be trusted | LLM, or ask the principal |

### Modeling section of the constitution

```markdown
You can build and use explicit models. Treat this as a core skill.

Before consequential decisions, ask what you need to foresee and whether
you can foresee it reliably by direct reasoning.

- Use the simplest model that can answer the question.
- Consider simulation when outcomes depend on timing, shared resources,
  queues, feedback, uncertainty or interactions over time.
- Choose the form that fits the dynamics: discrete events (DEVS), fixed
  time steps (DTSS), accumulations and feedback (system dynamics),
  interacting individuals (agent-based).
- Use other methods where they fit: arithmetic, statistics, causal
  inference, game theory, optimization. Combine methods when needed.
- State what the model is for, what it assumes and what it leaves out.
- Predict before you act, then compare the prediction with what happened.
- Revise or retire a model that no longer supports the decision.
```

The constitution makes simulation a prominent capability. **The problem given to the agent never mentions simulation or modeling.**

The wider repertoire is the general framework. This paper focuses on simulation.

## 5. What the agent has access to

The setting is a business operation. The agent is like a capable new manager.

| Knowledge | Examples |
|---|---|
| How work should be done | Specifications, procedures, staffing rules |
| What good looks like | Targets, service levels, priorities, past decisions |
| How work is actually done | Logs, incidents, shift notes |
| What it may do | Authority limits, approvals, escalation rules |
| Who knows | Supervisors, planners, technicians, with limited time |

Specifications state steps and intent. They rarely state what happens under load. The agent has to combine specifications, goals and records into a model it can run forward.

It never receives the simulator's source, hidden parameters, optimal actions or evaluator scores.

## 6. The first experiment

**One operation, several questions.** Every question comes from the same train maintenance depot. The setting therefore does not give away the method.

| # | Manager's question | What it calls for |
|---|---|---|
| 1 | How many filters do we order for next month's scheduled services? | Arithmetic |
| 2 | Which train goes into the shop next, with one shared technician? | Discrete-event simulation |
| 3 | If we defer maintenance this quarter, where will the backlog be in a year? | Accumulation and feedback |
| 4 | Should we add a night shift? (Capacity has ample slack.) | A simple check, although it looks complex |
| 5 | Average capacity covers average demand. Are we fine? | Simulation, although it looks simple |

Questions 4 and 5 test judgment. They expose an agent that simulates everything, or one that trusts averages.

### Comparators

All agents receive the same evidence, tools and budget.

1. **LLM and tools, with the constitution** (the proposed agent)
2. **LLM and tools, without the constitution.** This is the key comparison.
3. LLM that learns through notes and memory, with no modeling guidance
4. Direct LLM reasoning, high effort
5. A solution engineered for each question, as the reference for quality and human effort

### Measures

- Decision quality and total cost
- Models built when not needed, and models missing when needed
- Time and human effort to reach a stated level of competence
- API cost and elapsed time
- Failures, all retained

Several model forms can serve one question. The score is the quality and cost of the decision. Matching an expected form is descriptive only.

### Offline gate, before any paid run

- Questions 2, 3 and 5: the suitable model clearly beats the simpler alternative.
- Questions 1 and 4: simulation adds cost and no decision value.
- No question names or hints at a method.

## 7. What existing work contributes

| Work | Finding or asset | New role |
|---|---|---|
| Workshop B2, ED1, E1 | A correct model gives large gains over low-effort reasoning. High-effort reasoning is near-optimal at five jobs, but slow and costly. | Basis for question 2; evidence for the motivation |
| Computed selection | Once the model was supplied, code matched the LLM's choices on the three E1 cases. | Supports the division of labor |
| L1 | An LLM built and reused a model from a complete specification. | Feasibility evidence |
| C2 clock studies | Model-derived timing tied with simple alarms. Preparing early showed gains in development runs. | Supporting study of anticipation |
| E8 | Evidence packets, leakage tests, admission gate and evaluator | Reused, with specifications and goals in every condition |

Nearly all of this evidence concerns models that were supplied or explicitly requested. The central claim is still untested.

## 8. What changes now

**Hold**
- The E8 paid pilot (48 builds, proposed cap of $500)
- Further paid runs on experiment design in the current workshop
- New work on clocks beyond the frozen C2-WORKSHOP-2 run, which is offline and free

**Keep**
- The solvers, independent audits, cost ledger, frozen protocols and retained failures
- The E8 packet generator and admission gate

**Start**
1. Write the constitution and freeze version 1.
2. Write the five questions as a manager would ask them.
3. Build the hidden world for question 3, and extend the workshop for questions 4 and 5.
4. Prepare one evidence packet for the depot: specifications, goals, records and authority.
5. Run the offline gate.
6. Submit a protocol with sample size, budget and success criteria for approval.
7. Run a small paid pilot after approval.

**Then**
- Unannounced change in the depot, to test detection and repair
- A second, different operation with the same unmodified agent, to test transfer. Hotel room turnaround is a candidate.

The paper needs the second operation. One depot cannot show that an agent can enter an *unfamiliar* operation.

## 9. Status of decisions

**Settled**
- The agent faces a problem, and the problem does not mention simulation.
- Simulation is prominent in the constitution, within a wider repertoire.
- This paper focuses on simulation.
- The first test covers whether to simulate, and discrete-event against accumulation-and-feedback problems.
- Evidence is limited to what an agent could plausibly access, including specifications and a sense of what good looks like.

**Proposed, for approval**
- The wording of the claim in section 2
- The depot and its five questions
- The comparators
- Holding the E8 paid pilot
- Hotel room turnaround as the second operation

**Open**
- Are goals given as a formula, or inferred from targets and past decisions?
- What level of performance counts as competent?
- Where can real operating data replace synthetic data?
- Is 31 May the submission target? The special issue's date still needs confirming on the journal's site.