"""Plot observed machine occupancy for one completed ED1 paired case."""
import argparse
from copy import deepcopy
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Patch


COLORS = {'setup': '#315882', 'process': '#21877f', 'inspect': '#d49624',
          'rework': '#a74f55', 'await_inspection': '#d4dbe3'}


def segments(initial, episode):
    state = deepcopy(initial)
    spans = [[], []]
    for step in episode['steps']:
        action = step['action']
        if action != 'wait':
            kind, job = action.split(':')
            machine = (next(m for m in state['machines'] if m['phase'] == 'idle')
                       if kind == 'start' else next(m for m in state['machines'] if m['job'] == job))
            machine.update(job=job, phase='setup' if kind == 'start' else 'inspect')
        observation = step['observation']
        for i, machine in enumerate(state['machines']):
            if machine['phase'] == 'idle':
                continue
            segment = [state['now'], observation['time'], machine['job'], machine['phase']]
            if spans[i] and spans[i][-1][1] == segment[0] and spans[i][-1][2:] == segment[2:]:
                spans[i][-1][1] = segment[1]
            else:
                spans[i].append(segment)
        state = {'now': observation['time'], 'jobs': initial['jobs'],
                 'done': observation['job_completion_times'], 'machines': deepcopy(observation['machines'])}
    return spans


def plot(run, out, case):
    manifest = json.loads((run / 'manifest.json').read_text())
    arms = manifest['arms']
    initial = manifest['snapshots'][case]
    episodes = [json.loads((run / f'case-{case}-{arm}.json').read_text()) for arm in arms]
    assert all(e['status'] == 'completed' for e in episodes)
    end = max(e['final_state']['now'] for e in episodes)
    fig, axes = plt.subplots(len(arms), 1, figsize=(11.5, 6.2), sharex=True, layout='constrained')
    labels = {'D': 'Direct reasoning', 'F': 'Fixed experiments', 'A': 'Agent-designed experiments'}
    for ax, arm, episode in zip(axes, arms, episodes):
        for machine, spans in enumerate(segments(initial, episode)):
            for start, stop, job, phase in spans:
                ax.barh(machine, stop-start, left=start, height=.55, color=COLORS[phase], edgecolor='white', linewidth=.6)
                if stop-start >= .8:
                    ax.text((start+stop)/2, machine, job, ha='center', va='center', fontsize=9,
                            color='#15283d' if phase in ('await_inspection','inspect') else 'white')
        ax.set_yticks([0, 1], ['Machine 1', 'Machine 2'])
        ax.set_ylim(1.55, -.55)
        ax.set_title(f"{arm} · {labels[arm]}     |     realized cost {episode['terminal_cost']:g}", loc='left', fontsize=11)
        ax.set_xlim(0, end+.5)
        ax.spines[['top','right','left']].set_visible(False)
        ax.grid(axis='x', alpha=.13)
        ax.set_axisbelow(True)
    axes[-1].set_xlabel('Simulated minutes; letters identify jobs')
    axes[0].legend(handles=[Patch(facecolor=color, label=phase.replace('_',' ').title()) for phase,color in COLORS.items()],
                   loc='lower left', bbox_to_anchor=(0,1.22), ncol=5, frameon=False, fontsize=9)
    stage = 'calibration' if 'calibration' in run.name else 'development'
    fig.suptitle(f'Observed workshop schedules · {stage} case {case + 1}', fontsize=15, x=.02, ha='left')
    out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / 'schedule.png', dpi=180)
    fig.savefig(out / 'schedule.svg')
    plt.close(fig)


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--case', type=int, default=0)
    args=parser.parse_args()
    plot(args.run, args.out, args.case)
