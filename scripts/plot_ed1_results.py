"""Plot every ED1 development case; no network calls or controller inputs."""
import argparse
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def plot(run, out):
    evaluation = json.loads((run / 'evaluation_PRIVATE.json').read_text())
    references = json.loads((run / 'references_PRIVATE.json').read_text())
    rows = evaluation['cases']
    count = len(references['cases'])
    colors = {'D': '#315882', 'F': '#21877f', 'A': '#c48120'}
    labels = {'D': 'Direct', 'F': 'Fixed experiments', 'A': 'Agent-designed experiments'}
    offsets = {'D': -.15, 'F': 0, 'A': .15}
    fig, axes = plt.subplots(2, 1, figsize=(11.5, 7), sharex=True, layout='constrained')
    for arm in 'DFA':
        complete = [r for r in rows if r['arm'] == arm and r['status'] == 'completed']
        for ax, field in zip(axes, ['terminal_cost', 'sum_action_regret_PRIVATE']):
            ax.scatter([r['case']+1+offsets[arm] for r in complete], [r[field] for r in complete],
                       label=labels[arm], color=colors[arm], s=44, alpha=.9)
    axes[0].scatter([r['case']+1 for r in references['cases']], [r['rule_realized_cost'] for r in references['cases']],
                    marker='x', color='#707780', label='Supplied rule reference', s=34)
    for row in rows:
        if row['status'] != 'completed':
            axes[0].annotate(f"{row['arm']}: incomplete", xy=(row['case']+1, 1),
                             xytext=(row['case']+.45, 16), fontsize=9, color=colors[row['arm']],
                             arrowprops={'arrowstyle': '->', 'color': colors[row['arm']], 'linewidth': .8})
    axes[0].set_ylabel('Realized weighted tardiness')
    axes[1].set_ylabel('Sum of action regret\nat visited states')
    axes[0].set_title('Operational outcome · same actual-world stream within each case', loc='left', fontsize=11)
    axes[1].set_title('Decision quality · private optimal-continuation reference', loc='left', fontsize=11)
    axes[0].legend(loc='upper left', bbox_to_anchor=(0,1.21), ncol=4, frameon=False, fontsize=9)
    for ax in axes:
        ax.spines[['top','right']].set_visible(False)
        ax.grid(axis='y', alpha=.15)
        ax.set_axisbelow(True)
        ax.set_ylim(bottom=-.5)
    axes[1].set_xticks(range(1,count+1))
    axes[1].set_xlim(.5,count+.5)
    axes[1].set_xlabel('Frozen development case (one LLM episode per arm per case)')
    fig.suptitle('ED1 development · every case retained', fontsize=15, x=.02, ha='left')
    out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out/'case_results.svg')
    fig.savefig(out/'case_results.png', dpi=180)
    plt.close(fig)


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args=parser.parse_args()
    plot(args.run,args.out)
