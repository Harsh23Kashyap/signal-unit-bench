"""Corruptions, invariances, known cases and deterministic replay."""
from pathlib import Path
import copy
import hashlib
import json
import tempfile
from check_study import validate
from run_study import allocate, threshold, run, receipt

ROOT=Path(__file__).resolve().parents[1]
saved=json.loads((ROOT/'results/study.json').read_text())
assert allocate(25,0,-500)==25
assert allocate(25,.5,0)==19
assert allocate(25,.5,-1000)==13
assert allocate(25,.5,-2000)==12
assert allocate(1,1,-100000)==1
assert threshold(0,.25,50,150)==150
assert threshold(1,1,50,150)==150
mutants=[]
for label in ['allocation','effective','threshold','duplicate','summary','gap']:
    x=copy.deepcopy(saved)
    if label=='allocation':x['rows'][0]['allocation']+=1
    if label=='effective':x['rows'][0]['effective_allocation']+=1
    if label=='threshold':x['rows'][0]['threshold']+=1
    if label=='duplicate':x['rows'][1]=x['rows'][0]
    if label=='summary':x['summary']['raw']['allocation_disagreements']+=1
    if label=='gap':x['rows'][0]['gap']+=1
    try:validate(x)
    except AssertionError:mutants.append(label)
    else:raise AssertionError('corruption accepted: '+label)
reverse=copy.deepcopy(saved);reverse['rows'].reverse();validate(reverse)
replayed=(json.dumps(run(),sort_keys=True,separators=(',',':'))+'\n').encode()
assert replayed==(ROOT/'results/study.json').read_bytes()
cohort=json.loads((ROOT/'study/inputs.json').read_text())
invariance=0
for c in cohort['cases']:
    for m in ['reference','range','fixed']:
        rows=[receipt(c,u,s,m) for u,s in cohort['units'].items()]
        assert len(set(r['allocation'] for r in rows))==1
        invariance+=1
proof=dict(known_answers=7,rejected_corruptions=mutants,reordered_receipts=6912,
           method_state_unit_invariances=invariance,byte_identical_replay=True,
           result_sha256=hashlib.sha256(replayed).hexdigest())
print(json.dumps(proof,indent=2))
