"""Deterministic audit of an isolated allocation rule; no workload simulation."""
from pathlib import Path
import hashlib
import json
import math
import sys

ROOT = Path(__file__).resolve().parents[1]
METHODS = ['raw', 'reference', 'range', 'fixed']


def threshold(gamma, r, low, high):
    if gamma <= 0:
        return high
    base = gamma * low + (1 - gamma) * high
    return base + (high-base) * ((math.exp(gamma*r)-1) / max(1e-12, math.exp(gamma)-1))


def allocate(p, gamma, gap):
    scaled = p * min(math.exp(gamma*gap), 1-min(.9, gamma))
    difference = p - min(math.ceil(scaled), p)
    return max(int(p-gamma*difference), 1)


def receipt(case, unit, scale, method):
    low, high, signal = [case[k]*scale for k in ['L', 'U', 'signal']]
    g, p, r = [case[k] for k in ['gamma', 'parallelism', 'relative_importance']]
    if method == 'reference':
        low, high, signal = low/scale, high/scale, signal/scale
    limit = threshold(g, r, low, high)
    admitted = signal <= limit
    gap = low-signal
    if method == 'range':
        gap = gap/(high-low) if high > low else 0
    count = p if method == 'fixed' else allocate(p, g, gap)
    return dict(case=case['id'], unit=unit, method=method, scale=scale,
                low=low, high=high, signal=signal, threshold=limit,
                admitted=admitted, gap=gap, allocation=count,
                effective_allocation=count if admitted else 0)


def summarize(rows):
    summary = {}
    for method in METHODS:
        groups = [[r for r in rows if r['method']==method and r['case']==i]
                  for i in range(1,577)]
        summary[method] = dict(states=len(groups),
            allocation_disagreements=sum(len({r['allocation'] for r in group})>1 for group in groups),
            admission_disagreements=sum(len({r['admitted'] for r in group})>1 for group in groups),
            effective_disagreements=sum(len({r['effective_allocation'] for r in group})>1 for group in groups),
            max_allocation_span=max(max(r['allocation'] for r in group)-min(r['allocation'] for r in group) for group in groups))
    baseline = {r['case']:r['allocation'] for r in rows if r['method']=='raw' and r['unit']=='g'}
    for method in METHODS:
        summary[method]['gram_policy_changes'] = sum(r['allocation']!=baseline[r['case']] for r in rows if r['method']==method and r['unit']=='g')
    return summary


def run():
    seal=json.loads((ROOT/'study/seal.json').read_text())
    for name,digest in seal['sha256'].items():
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest, name
    cohort=json.loads((ROOT/'study/inputs.json').read_text())
    rows=[receipt(c,u,s,m) for c in cohort['cases'] for u,s in cohort['units'].items() for m in METHODS]
    return dict(scope='Authored decision-kernel receipts; no DAG/model/cluster execution',
                cases=len(cohort['cases']), rows=rows, summary=summarize(rows))


if __name__=='__main__':
    result=run()
    data=(json.dumps(result,sort_keys=True,separators=(',',':'))+'\n').encode()
    target=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'results/study.json'
    if target.exists():
        raise FileExistsError("Refusing to replace saved output: "+str(target))
    target.write_bytes(data)
    print(json.dumps(result['summary'],indent=2))
    print('Result SHA256',hashlib.sha256(data).hexdigest())
