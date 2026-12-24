"""Explicit action / inspection-outcome tree; conditional bounds, no invented priors.

Engineering explorer, not a supplied optimal-policy performance baseline yet.
The action generator is supplied and currently uses the public contract oracle.
"""
from copy import deepcopy
from itertools import product
from .oracle import legal
from .spec import cost


def explore(predict, state, depth=3, budget=250):
    nodes=[];queries=0
    def visit(s,remaining):
        nonlocal queries
        idx=len(nodes);node={'id':idx,'state':deepcopy(s),'edges':[]};nodes.append(node)
        if len(s['done'])==len(s['jobs']):node.update(terminal=True,value=cost(s));return idx
        if remaining==0 or queries>=budget:node['truncated']=True;return idx
        for action in legal(s)+[None]:
            if queries>=budget:node['truncated']=True;break
            # Commit once, then branch from this shared post-action snapshot.
            committed=predict(s,action,s['now'],{});queries+=1
            deadlines=[m['end'] for m in committed['machines'] if m['end'] is not None]
            deadlines += [p['release'] for j,p in s['jobs'].items() if p['release']>s['now']]
            if not deadlines:continue
            at=min(deadlines)
            uncertain=[m['job'] for m in committed['machines'] if m['phase']=='inspect' and m['end']==at and m['inspections']==0]
            for outcomes in product(['pass','fail'],repeat=len(uncertain)):
                if queries>=budget:node['truncated']=True;break
                scenario=dict(zip(uncertain,outcomes))
                after=predict(committed,None,at,scenario);queries+=1
                child=visit(after,remaining-1)
                node['edges'].append({'action':action,'outcomes':scenario,'child':child})
        return idx
    root=visit(deepcopy(state),depth)
    return {'root':root,'nodes':nodes,'model_queries':queries,'budget':budget,
            'scope':'conditional tree only; truncated leaves have no asserted value or optimality'}
