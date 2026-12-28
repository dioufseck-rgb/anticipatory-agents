"""What the agent is given: a manager's brief and operating records."""
from pathlib import Path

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

# The simulation-knowledge experiment. Two factors, each present or absent. A cell without
# a brief gets a neutral text of about the same length in its place, so that the amount of
# text is the same in all four cells. The briefs state general method and say nothing
# about this depot.
METHODOLOGY = """## Running a simulation study
A simulation is an experiment on a model. Treat it as a study with stages.

1. Formulate. State the decision, the measures of performance and the options to
   compare.
2. Describe the system. Write down the entities, resources, rules and the sources
   of randomness. List your assumptions and what you leave out.
3. Model the inputs. For each source of randomness, fit a distribution to the data
   and check the fit. Test for independence. Test for change over time: trend,
   cycles and shifts. Where data are few, carry the uncertainty about the
   parameter forward.
4. Verify the program. Check that the code does what the description says, with
   traces, simple cases and hand calculations.
5. Validate the model. Compare model output with the real record. Where you can,
   keep some data aside and validate on that. State the conditions under which the
   model has been shown to hold.
6. Design the experiment. Decide the starting state, the run length and the number
   of replications. Compare options on the same random numbers.
7. Analyze the output. Report intervals as well as means. Before preferring one
   option, check that its advantage exceeds sampling error.
8. Probe the result. Vary the uncertain inputs. Test the chosen option under
   conditions the data did not contain.
9. Document. Record the assumptions, the experiments and the limits, so that the
   study can be repeated and the model revised."""

FORMALISM = """## Specifying a model in DEVS
DEVS describes a system as components that hold state and change it at events.

Atomic model. A component has a state, a time advance that says how long it stays
in that state if nothing arrives, an internal transition taken when that time is
up, an external transition taken when an input arrives, and an output produced
just before an internal transition.

Coupled model. Components are connected by routing outputs to inputs. A coupled
model behaves as a component, so models can be built in layers.

Three separate things. The model says how the system behaves. The simulator
executes any model and holds no knowledge of the system. The experimental frame
states the question: which inputs are applied, which outputs are observed and
under what conditions the model is meant to hold.

Validity. A model can reproduce past data, predict data not yet seen, or mirror
how the system is built. Say which of these you have shown.

Using `devs.py`. This file is in your folder. It provides `Atomic`, `Coupled` and
`simulate`, and its first lines show an example. Subclass `Atomic` and define
`time_advance`, `output`, `internal` and `external`. Connect components in a
`Coupled`. Keep the experiment (inputs, replications, measures) outside the model."""

NEUTRAL_A = """## Writing to the manager
The manager reads what you write between other tasks. Write for that reader.

1. Lead. Put the main point in the first sentence of anything you write for the
   manager.
2. Sentences. Keep them short. One idea in each. Prefer the active voice.
3. Words. Use plain words. Where a technical term is needed, use the same term
   every time and do not swap it for a synonym later.
4. Names. Call things what the depot calls them. Do not invent labels for jobs,
   days or people that the manager would have to decode. If two names are in use
   for the same thing, pick the one on the depot's own paperwork.
5. Abbreviations. Spell a term out the first time it appears. Avoid abbreviations
   that are used only once or twice.
6. Paragraphs. One topic in each, in five sentences or fewer. Leave a blank line
   between them. Do not use headings in a text shorter than a page.
7. Lists. Use a list when items are parallel and there are at least three of
   them. Otherwise write a sentence.
8. Tone. Be direct and polite. Leave out greetings, thanks and closing remarks.
   Do not use exclamation marks or capitals for emphasis.
9. Length. Stop when the point is made. A short text that is read is worth more
   than a long one that is skimmed."""

NEUTRAL_B = """## Numbers, dates and names in text
Texts written for the manager follow the depot's house conventions.

Money. Amounts are in dollars. Write a dollar sign before the figure and a comma
between thousands. Round to the nearest dollar unless cents matter to the reader.

Time. Durations are in hours. Weeks are referred to by their number. Days are
named in full. Times of day use the twenty-four hour clock.

Numbers in text. Spell out one to nine in running text and use figures from 10.
Use figures with units in every case. Use a point as the decimal mark. Do not
start a sentence with a figure.

Names. File names are lower case, without spaces, with words joined by an
underscore. A name should say what the file holds. Keep one spelling for a name
once you have chosen it.

Tables. Use a table only for figures that are read across and down. Give every
column a heading and put the unit in the heading, not in the cells. Align figures
on the right.

Capitals and marks. Use sentence case in headings. Do not underline. Use straight
quotation marks. Put a space between a figure and a unit written as a word, as in
8 hours."""

CELLS = {'neutral': (NEUTRAL_A, NEUTRAL_B), 'methodology': (METHODOLOGY, NEUTRAL_B),
         'formalism': (NEUTRAL_A, FORMALISM), 'both': (METHODOLOGY, FORMALISM)}
KERNEL = Path(__file__).with_name('devs_kernel.py')

ARMS = ('control', 'constitution', *CELLS)


def system_prompt(arm):
    if arm not in ARMS:
        raise ValueError('unknown arm')
    sections = CELLS.get(arm, (CONSTITUTION,) if arm == 'constitution' else ())
    return '\n\n'.join(('You run operations on behalf of a manager.', OPERATING, *sections))


def starting_files(arm):
    """Files already in the agent's folder when it takes over."""
    if arm not in ARMS:
        raise ValueError('unknown arm')
    return {'devs.py': KERNEL.read_text()} if arm in ('formalism', 'both') else {}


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
