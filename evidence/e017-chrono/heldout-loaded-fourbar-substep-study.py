import sys,json,copy
sys.path.insert(0,__import__('os').path.join(__import__('os').path.dirname(__file__),'..','..'))
from mechforge import chrono_examples as ce, chrono_dynamics as cd
base=ce.cases()['heldout_forward_loaded_fourbar'][1]
out={}
for sub in [50,100,200,400]:
    s=copy.deepcopy(base); s['chrono']['substeps']=sub
    r=cd.search(s); e=r['summary']['max_errors']; W=r['chrono_rows'][-1]['motor_net_work_j']
    out[sub]={'work_j':e['work_j'],'energy_residual_j':e['energy_residual_j'],'angle_rad':e['angle_rad'],'final_work_j':W,'status':r['summary']['status']}
    print(sub,out[sub])
json.dump(out,open('heldout-loaded-fourbar-substep-study.json','w'),indent=1)
