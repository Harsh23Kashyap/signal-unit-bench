"""Validate receipts with independently arranged Decimal arithmetic."""
from pathlib import Path
from decimal import Decimal as D, localcontext, ROUND_CEILING
import collections
import hashlib
import json
import sys

ROOT=Path(__file__).resolve().parents[1]


def validate(result):
    inputs=json.loads((ROOT/'study/inputs.json').read_text())
    cases={c['id']:c for c in inputs['cases']}
    assert result['cases']==576 and len(result['rows'])==6912
    seen=set()
    groups=collections.defaultdict(list)
    with localcontext() as context:
        context.prec=60
        for row in result['rows']:
            key=(row['case'],row['unit'],row['method'])
            assert key not in seen; seen.add(key)
            c=cases[row['case']]; factor=D(str(inputs['units'][row['unit']]))
            assert row['scale']==float(factor)
            low,high,signal=[D(str(c[k]))*factor for k in ['L','U','signal']]
            if row['method']=='reference':low,high,signal=[v/factor for v in [low,high,signal]]
            g=D(str(c['gamma']));r=D(str(c['relative_importance']));p=c['parallelism']
            base=g*low+(1-g)*high
            limit=high if not g else base+(high-base)*((g*r).exp()-1)/(g.exp()-1)
            for name,v in [('low',low),('high',high),('signal',signal),('threshold',limit)]:
                assert abs(D(str(row[name]))-v)<=D('1e-10')*max(abs(v),1),(key,name)
            gap=low-signal
            if row['method']=='range':gap=gap/(high-low) if high>low else D(0)
            assert abs(D(str(row['gap']))-gap)<=D('1e-10')*max(abs(gap),1)
            # The audited implementation uses binary64 exp; retain its underflow to zero.
            exponential=D(str(float((g*gap).exp())))
            cap=1-min(D('.9'),g)
            scaled=D(p)*min(exponential,cap)
            ceil=int(scaled.to_integral_value(rounding=ROUND_CEILING))
            expected=p if row['method']=='fixed' else max(int(D(p)-g*(p-min(ceil,p))),1)
            assert row['allocation']==expected,(key,row['allocation'],expected)
            expected_admission=signal<=limit
            if row['admitted']!=expected_admission:
                assert abs(signal-limit)<D('1e-12')*max(abs(limit),1),('not a boundary',key)
            assert row['effective_allocation']==(expected if row['admitted'] else 0)
            groups[(row['method'],row['case'])].append(row)
    assert len(seen)==6912 and len(groups)==2304
    raw={i:next(r['allocation'] for r in groups['raw',i] if r['unit']=='g') for i in cases}
    for m in ['raw','reference','range','fixed']:
        gs=[groups[m,i] for i in cases]
        expected=dict(states=576,
            allocation_disagreements=sum(len(set(r['allocation'] for r in g))!=1 for g in gs),
            admission_disagreements=sum(len(set(r['admitted'] for r in g))!=1 for g in gs),
            effective_disagreements=sum(len(set(r['effective_allocation'] for r in g))!=1 for g in gs),
            max_allocation_span=max(max(r['allocation'] for r in g)-min(r['allocation'] for r in g) for g in gs),
            gram_policy_changes=sum(next(r['allocation'] for r in groups[m,i] if r['unit']=='g')!=raw[i] for i in cases))
        assert result['summary'][m]==expected,m
    return len(seen)


if __name__=='__main__':
    file=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'results/study.json'
    data=json.loads(file.read_text())
    n=validate(data)
    print('Independent Decimal checker:',n,'receipts and all summary denominators passed')
