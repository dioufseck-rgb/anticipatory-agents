"""Prospective design constants, independent of evaluation outcomes."""
from pathlib import Path
import hashlib
ROOT=Path(__file__).resolve().parents[2]
CONDITIONS=('no_change','workload','capacity','failure','new_type')
ARMS=('fixed','rule_real_frozen','rule_real_refit','rule_model_frozen','rule_model_refit','planner_frozen','planner_refit')
WEEKS=104
TRIAL_SEEDS=tuple(range(1120000,1120004))
SYNTHETIC_SEEDS=tuple(range(1130000,1130004))
EVALUATION_SEEDS=tuple(range(1140000,1140032))
FORECAST_SEED_BASE=1150000
RETUNE_SEEDS=(1160000,1160001)
QUALIFICATION_SEED=1170000
BOOTSTRAP_SEED=1180000
BOOTSTRAP_DRAWS=10000
RETUNE_WEEKS=26
REFIT_INTERVAL=8
REFIT_WINDOW=16
PRIOR_WEEKS=8
PLANNER_SETTING={'futures':128,'horizon':8,'continuation':'rule'}
MAX_OPEN_JOBS=2000
MAX_EPISODE_SECONDS=1200.
REBUILD_FILES=('world.py','independent.py','planner.py','baselines.py','novelty.py','experiment.py')
CONFIRMATORY_FILES=('design.py','policies.py','experiment.py')


def source_hashes():
    paths=[ROOT/'studies/depot2_rebuild'/n for n in REBUILD_FILES]
    paths += [Path(__file__).parent/n for n in CONFIRMATORY_FILES]
    return {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


def design_dict():
    return {'conditions':list(CONDITIONS),'arms':list(ARMS),'weeks':WEEKS,
            'trial_seeds':list(TRIAL_SEEDS),'synthetic_seeds':list(SYNTHETIC_SEEDS),
            'evaluation_seeds':list(EVALUATION_SEEDS),'forecast_seed_base':FORECAST_SEED_BASE,
            'retune_seeds':list(RETUNE_SEEDS),'retune_weeks':RETUNE_WEEKS,
            'qualification_seed':QUALIFICATION_SEED,'bootstrap_seed':BOOTSTRAP_SEED,'bootstrap_draws':BOOTSTRAP_DRAWS,
            'refit_interval':REFIT_INTERVAL,'refit_window':REFIT_WINDOW,'prior_weeks':PRIOR_WEEKS,
            'planner_setting':PLANNER_SETTING,'max_open_jobs':MAX_OPEN_JOBS,
            'max_episode_seconds':MAX_EPISODE_SECONDS,
            'safeguard':'Every policy and simulated continuation uses quota four when opening PM work exists.',
            'primary_contrasts':['planner_frozen minus rule_real_frozen','planner_refit minus rule_real_refit'],
            'primary_estimand':'Average five conditions equally within seed; paired seeds are analysis units; 97.5% bootstrap interval for each of two primary contrasts (nominal Bonferroni family 95%).',
            'primary_complete_case_rule':'Both arms must complete all five conditions for a seed to enter its primary contrast; all-attempt bounds and failures remain separate.',
            'secondary_contrasts':['rule_model_frozen minus rule_real_frozen','rule_model_refit minus rule_real_refit','all per-condition comparisons'],
            'secondary_inference':'Exploratory 95% paired-seed bootstrap intervals; no multiplicity adjustment.',
            'information':'No true-law argument is delivered to any policy. Common initial fit; same refit procedure/schedule, own-policy later public records.',
            'paid_calls':0,'llm_calls':0}
