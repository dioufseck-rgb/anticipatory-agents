"""Reproducible, descriptive audit of the supplied main-study sizing model.

This does not estimate P2 power or infer corrected pilot outcomes. Simulations
reuse the supplied P1 effect generator to isolate the analysis-rule change.
"""
from itertools import combinations
import json
import math
from pathlib import Path

import numpy as np
from scipy.stats import t

SEED = 20261205
SIMS = 20000
rng = np.random.default_rng(SEED)


def test_seasons(p, a):
    """Pooled t and exact, two-sided unstudentized permutation on equal groups.

    For equal group sizes, the ordering of absolute pooled-t statistics over
    permutations equals the ordering of absolute differences in means.
    Both observed labellings and their complements are included. Ties count.
    """
    n, R = p.shape
    values = np.concatenate([p, a], axis=1)
    combos = list(combinations(range(2*R), R))
    weights = -np.ones((len(combos),2*R), dtype=float)/R
    for i, group in enumerate(combos):
        weights[i, list(group)] = 1/R
    diff = p.mean(axis=1)-a.mean(axis=1)
    pooled_sd = np.sqrt((p.var(axis=1,ddof=1)+a.var(axis=1,ddof=1))/2)
    se = pooled_sd*np.sqrt(2/R)
    with np.errstate(divide='ignore',invalid='ignore'):
        ts = diff/se
    ts = np.where((se == 0) & (diff == 0), 0., ts)
    probs = np.empty(n)
    for start in range(0,n,500):
        stop = min(start+500,n)
        perm = values[start:stop]@weights.T
        probs[start:stop] = (np.abs(perm)>=np.abs(diff[start:stop,None])-1e-12).mean(axis=1)
    forward = diff < 0
    return {
        'R':R,'sims':n,'permutations':len(combos),
        'minimum_two_sided_p':2/len(combos),
        'pooled_t_expected_direction_alpha05':float(np.mean(ts < -t.ppf(.975,2*R-2))),
        'permutation_expected_direction_alpha05':float(np.mean(forward & (probs<=.05))),
        'permutation_expected_direction_alpha025':float(np.mean(forward & (probs<=.025))),
        'permutation_either_direction_alpha05':float(np.mean(probs<=.05)),
        'permutation_either_direction_alpha025':float(np.mean(probs<=.025)),
        'mean_persistent':float(p.mean()),'mean_amnesic':float(a.mean()),
        'mean_difference':float(diff.mean()),
    }


def effort(R,sigma,saving,rho=0.,null=False):
    K=7
    # Averaged K contrasts with marginal residual variance 2*sigma^2 and
    # pairwise within-season contrast correlation rho.
    sd = math.sqrt(2*sigma*sigma*(1+(K-1)*rho)/K)
    a = rng.normal(0,sd,size=(SIMS,R))
    p = rng.normal(0,sd,size=(SIMS,R))
    if not null:
        s = np.maximum(0,rng.normal(saving,.05,size=(SIMS,R)))
        if np.any(s >= 1): raise ValueError('supplied saving generator drew s >= 1')
        p += np.log1p(-s)
    out=test_seasons(p,a)
    out.update(sigma=sigma, saving=saving, within_season_kind_contrast_rho=rho,
               generator='exchangeable zero-effect null' if null else 'supplied clipped-saving generator')
    return out


def planted(R,constant):
    a = rng.binomial(7,.7,size=(SIMS,R)).astype(float)
    p = (constant + rng.binomial(6,.1,size=(SIMS,R))).astype(float)
    out=test_seasons(p,a)
    out.update(fixed_persistent_misses=constant,
               scope='red seven tasks' if constant==1 else 'original generator, requires full-cycle interpretation')
    return out


def main():
    rows=[effort(R,sigma,saving) for R in (5,6) for sigma in (.16,.25)
          for saving in (.15,.20,.25)]
    dependence=[effort(5,.16,.20,rho=rho) for rho in (.2,.5)]
    null=[effort(5,.16,0,null=True),effort(5,.16,0,null=False)]
    plants=[planted(R,constant) for R in (3,5,6) for constant in (1,2)]
    out={'seed':SEED,'sims_per_row':SIMS,
         'maximum_binomial_monte_carlo_se':math.sqrt(.25/SIMS),
         'scope':'P1 under supplied effect model. Exact permutation uses two-sided absolute mean difference. P1 Holm rejection is bounded by alpha .025 (P2 unhelpful) and .05 (P2 passes first gate); no P2 power is assumed.',
         'effort':rows,'dependence_sensitivity':dependence,'null_checks':null,'planted':plants}
    Path('sizing_audit.json').write_text(json.dumps(out,indent=2)+'\n')
    print('R sigma saving  t_.05 exact_.05 exact_.025')
    for row in rows:
        print(row['R'],row['sigma'],row['saving'],
              *[f"{row[k]:.3f}" for k in ['pooled_t_expected_direction_alpha05',
                   'permutation_expected_direction_alpha05','permutation_expected_direction_alpha025']])
    for name,values in [('dependence',dependence),('null',null),('planted',plants)]:
        print(name)
        for row in values: print(json.dumps(row,sort_keys=True))


if __name__=='__main__':main()
