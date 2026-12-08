"""Run only reviewed threshold and allocation AST fragments, never upstream imports."""
from pathlib import Path
import ast
import json
from types import SimpleNamespace
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
source=ROOT/'sources/upstream/simulator/agents/spade_graphene_agent.py'
tree=ast.parse(source.read_text())
cls=next(n for n in tree.body if isinstance(n,ast.ClassDef))
threshold=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='_psi_gamma')
action=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='get_action')
start=next(i for i,n in enumerate(action.body) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='scaled' for t in n.targets))
block=action.body[start:start+3]
assert [n.targets[0].id for n in block]==['scaled','diff','use_exec']
fn=ast.FunctionDef(name='source_allocation',args=ast.arguments(posonlyargs=[],args=[ast.arg(arg=x) for x in ['self','L','curr_CI','use_exec_init']],kwonlyargs=[],kw_defaults=[],defaults=[]),body=block+[ast.Return(value=ast.Name(id='use_exec',ctx=ast.Load()))],decorator_list=[])
module=ast.fix_missing_locations(ast.Module(body=[threshold,fn],type_ignores=[]))
namespace={'np':np}
exec(compile(module,str(source),'exec'),namespace)
rows=json.loads((ROOT/'results/study.json').read_text())['rows']
inputs=json.loads((ROOT/'study/inputs.json').read_text())
cases={c['id']:c for c in inputs['cases']}
n=0; threshold_deltas=[]; admission_deltas=[]
for row in rows:
    if row['method']!='raw':continue
    c=cases[row['case']];s=SimpleNamespace(gamma=c['gamma'])
    count=namespace['source_allocation'](s,row['low'],row['signal'],c['parallelism'])
    assert count==row['allocation'],row
    limit=float(namespace['_psi_gamma'](s,c['relative_importance'],row['low'],row['high']))
    assert abs(limit-row['threshold'])<=1e-10*max(1,abs(limit))
    if limit!=row['threshold']:threshold_deltas.append(dict(case=c['id'],unit=row['unit'],difference=limit-row['threshold']))
    if (row['signal']<=limit)!=row['admitted']:admission_deltas.append(dict(case=c['id'],unit=row['unit']))
    n+=1
proof=dict(scope='Isolated reviewed AST fragments only; not full agent, model, Spark, DAG or trace execution',
           upstream_commit='46d3f0441279544e98b684f6bbf89347d5979bca',numpy=np.__version__,
           allocation_probes=n,allocation_agreements=n,threshold_probes=n,
           exact_threshold_float_differences=threshold_deltas,admission_differences=admission_deltas)
(ROOT/'results/upstream-probes-replay.json').write_text(json.dumps(proof,indent=2)+'\n')
print('Source allocations',n,'matched; threshold exact float deltas',len(threshold_deltas),'admission deltas',len(admission_deltas))
