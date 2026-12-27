"""What the agent is given: a manager's brief and operating records."""
from .native_depot import CURRENT_PLAN, HOURS, PM_STARTS


def brief(depot):
    return f"""# Running the maintenance depot

You are taking over weekly planning at a maintenance depot. Nobody has written
down how it behaves under pressure. You have its procedures, its costs and the
past year's records.

## Your job
Each Monday, someone must decide two things for the week:
- technician hours: one of {list(HOURS)}
- preventive jobs that may be started: one of {list(PM_STARTS)}

You will run the depot for the coming weeks. Keep total cost low over the
whole period, including the consequences of work left waiting.

## What things cost
- Booked hours: ${depot.regular} each up to 40 a week, ${depot.overtime} each above 40. Paid whether used or not.
- Repairs past their due time: $8 per job per clock hour until finished.
- Corrective jobs past their due time: $12 per job per clock hour.
- Preventive jobs past their due time: $0.10 per job per clock hour.
- Each incident that creates a corrective job: $200.

## Procedures
- One technician works at a time, for the first eight hours of each working day.
  32, 40 and 48 hours mean four, five and six working days, starting Monday.
- A started job is finished before another begins, even across days and weeks.
- Permitted preventive starts go first, oldest first. Otherwise repairs and
  corrective jobs are taken in order of arrival. A job already in progress does
  not use up a start.
- Two preventive jobs are released every Monday at the start of the week, due 120
  hours later.
- Repairs are due 24 hours after they arrive. Corrective jobs are due after 12.
- Work not finished stays open.
- Staff say that late preventive work leads to breakdowns. Nobody has measured it.
- The usual plan is {CURRENT_PLAN['hours']} hours and {CURRENT_PLAN['pm_starts']} preventive starts.

## Files
All times are hours; week n starts at hour 168*n, Monday at midnight. Weeks before
you took over are negative.
- `records.json`: one entry per completed week, oldest first, with fields week,
  hours, pm_starts, arrivals, completed, incidents, busy_hours, work_done,
  open_at_end and cost. `work` is measured in standard work units. `family` is
  the depot's own label for a kind of repair. `source` is the preventive job
  behind an incident.
- `state.json`: the current week and open jobs, with work remaining.
"""

OPERATING = """## How you operate
You are not called every week. Your code runs the depot between calls.
Write a file named `operate.py` that defines:

- `decide(state, records)` returning {"hours": ..., "pm_starts": ...}. It runs
  every Monday with the current state and all completed records.
- `check(state, records)` returning None, or a short text saying why you should
  be called back. It runs every Monday before `decide`.

Files you create are kept, and `operate.py` may import or read them. Each weekly
run has 20 seconds. If your code fails or returns something not allowed, the
usual plan is used for that week and you may be called back.

When you are called back you will not remember earlier conversations. You will
see only your files, the records and the reason. Leave yourself what you need.

Use `run_python` to work. Files are read and written in the current folder, and
only the Python standard library is available. When `operate.py` is ready, call
`commit`. Until you commit, nothing you change takes effect."""

CONSTITUTION = """## Modeling
You can build and use explicit models. Treat this as a core skill.

Before consequential decisions, ask what you need to foresee and whether you
can foresee it reliably by direct reasoning.

- Use the simplest model that can answer the question.
- Consider simulation when outcomes depend on timing, shared resources, queues,
  feedback, uncertainty or interactions over time.
- Choose the form that fits the dynamics: discrete events, fixed time steps,
  accumulations and feedback, or interacting individuals.
- Use other methods where they fit: arithmetic, statistics, causal inference,
  game theory, optimization. Combine methods when needed.
- State what the model is for, what it assumes and what it leaves out.
- Predict before you act, then compare the prediction with what happened.
- Revise or retire a model that no longer supports the decision.
- When you use a model to compare options, use enough samples that luck does
  not decide the comparison."""

ARMS = ('control', 'constitution')


def system_prompt(arm):
    if arm not in ARMS:
        raise ValueError('unknown arm')
    return 'You run operations on behalf of a manager.\n\n' + OPERATING + ('\n\n' + CONSTITUTION if arm == 'constitution' else '')


TOOLS = [
    dict(name='run_python', description='Run a Python 3 script in your folder. Returns what it prints and any error. '
         'Files written to the folder are kept. No network; standard library only; 60 seconds of CPU.',
         input_schema=dict(type='object', additionalProperties=False, required=['code'],
                           properties=dict(code=dict(type='string', description='Complete script to run')))),
    dict(name='commit', description='Put the current operate.py and its files into operation.',
         input_schema=dict(type='object', additionalProperties=False, required=['rationale'],
                           properties=dict(rationale=dict(type='string',
                               description='For the manager: what will be done, why, and what you expect to happen')))),
]
