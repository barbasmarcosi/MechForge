"""Versioned, provider-independent execution contract with auditable run folders."""
import argparse
import hashlib
import json
import os
import platform
import sys
import tempfile
from pathlib import Path


def canonical(value):
    return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


ARTIFACT_TASKS=('gear_cad','components','fem_solid','link_fem','stepped_shaft','axial_install','gear_centers','collision_sweep','requirements_to_machine')
SUMMARY_TASKS=('ir_refine','ir_search','load_feedback','external_dynamics','chrono_dynamics','gear_cad','components','fem_solid','link_fem','stepped_shaft','axial_install','fit_budget','gear_centers','functional_clearance','rotor_modal','collision_sweep','symbolic_crosscheck','complementary_checks','stage_moo','requirements_to_machine')


def execute(request, output):
    if not isinstance(request,dict) or set(request)!={'schema_version','task','spec'} or type(request['schema_version']) is not int or request['schema_version']!=1 or not isinstance(request['spec'],dict):
        raise ValueError('Expected schema_version=1, task, and spec object')
    task=request['task']
    if task not in ('fourbar_integrated','linear_reciprocation','planar_graph','graph_search','compiled_chain','forward_graph','physical_screen','shaft_screen','stage_screen','beam_fem','assembly_screen','external_dynamics','chrono_dynamics','gear_cad','components','fem_solid','link_fem','stepped_shaft','axial_install','fit_budget','gear_centers','functional_clearance','rotor_modal','collision_sweep','symbolic_crosscheck','complementary_checks','stage_moo','load_feedback','ir_search','ir_refine','typed_synthesis','requirements_to_machine'): raise ValueError('Unknown task')
    input_bytes=canonical(request)
    output=Path(output)
    if output.exists() or output.is_symlink(): raise FileExistsError('Run folder already exists')
    output.parent.mkdir(parents=True,exist_ok=True)
    # Temporary run folder in the destination filesystem, then publish on success.
    with tempfile.TemporaryDirectory(prefix='.mechforge-',dir=output.parent) as folder:
        stage=Path(folder)/'run'; stage.mkdir()
        (stage/'request.json').write_bytes(input_bytes)
        sources=['run.py']
        if task=='requirements_to_machine':
            from .machine import search
            sources+=['machine.py']
            if request['spec'].get('family') == 'typed_planar':
                sources+=['typed_cad.py','compiler.py','synthesis.py','ir.py','speed_ratio.py','rotary_support.py','chrono_dynamics.py','planar.py']
            if 'load_balance' in request['spec']:
                sources+=['planar_loads.py']
            if 'link_structure' in request['spec']:
                sources+=['link_fem.py','backends.py','workers/fem_solid.py']
            if 'linear_guides' in request['spec']:
                sources+=['linear_guide.py']
            if 'support_layout' in request['spec']:
                sources+=['support_layout.py']
            if 'support_response' in request['spec']:
                sources+=['support_response.py','functional_clearance.py']
            if 'assembly_clearance' in request['spec']:
                sources+=['assembly_clearance.py','joint_pins.py','slot_pins.py']
            if 'detailed_dynamics' in request['spec']:
                sources+=['detailed_dynamics.py']
            if 'pin_strength' in request['spec']:
                sources+=['pin_strength.py']
        elif task=='typed_synthesis':
            from .synthesis import search
            sources+=['synthesis.py','ir.py','planar.py','speed_ratio.py','rotary_support.py']
        elif task=='fourbar_integrated':
            from .pipeline import search,export_winner
            sources+=['pipeline.py','fourbar.py','verify.py','dynamics.py']
        elif task=='linear_reciprocation':
            from .architectures import search
            sources+=['architectures.py']
        elif task=='planar_graph':
            from .planar import search
            sources+=['planar.py']
        elif task=='graph_search':
            from .graph_search import search
            sources+=['graph_search.py','planar.py']
        elif task=='compiled_chain':
            from .compiler import search,export_winner
            sources+=['compiler.py','graph_search.py','planar.py']
        elif task=='forward_graph':
            from .forward import search
            sources+=['forward.py','planar.py']
        elif task=='physical_screen':
            from .physical import search
            sources+=['physical.py','drivetrain.py','actuation.py','drive_limits.py','forward.py','compiler.py','graph_search.py','planar.py']
        elif task=='shaft_screen':
            from .shaft import search
            sources+=['shaft.py','drivetrain.py']
        elif task=='stage_screen':
            from .stage import search
            sources+=['stage.py','shaft.py','drivetrain.py']
        elif task=='beam_fem':
            from .beam_fem import search
            sources+=['beam_fem.py']
        elif task=='external_dynamics':
            from .external import search
            sources+=['external.py','forward.py','planar.py']
        elif task=='chrono_dynamics':
            from .chrono_dynamics import search
            sources+=['chrono_dynamics.py','backends.py','workers/chrono_planar.py','forward.py','planar.py']
        elif task=='gear_cad':
            from .gear_cad import search
            sources+=['gear_cad.py','backends.py','workers/cq_gear_pair.py']
        elif task=='components':
            from .components import search
            sources+=['components.py','backends.py','workers/cq_components.py']
        elif task=='fem_solid':
            from .fem_solid import search
            sources+=['fem_solid.py','beam_fem.py','backends.py','workers/cad_prismatic.py','workers/fem_solid.py']
        elif task=='link_fem':
            from .link_fem import search
            sources+=['link_fem.py','planar.py','backends.py','workers/fem_solid.py']
        elif task=='stepped_shaft':
            from .stepped_shaft import search
            sources+=['stepped_shaft.py','stepped_shaft_screen.py','shaft_profile_dxf.py','axial_stage.py','shaft.py','shaft_drawing.py']
        elif task=='axial_install':
            from .axial_install import search
            sources+=['axial_install.py','stepped_shaft.py','axial_stage.py']
        elif task=='fit_budget':
            from .fit_budget import search
            sources+=['fit_budget.py','stepped_shaft.py']
        elif task=='gear_centers':
            from .gear_centers import search
            sources+=['gear_centers.py','fit_budget.py','axial_install.py','axial_stage.py','stepped_shaft.py',
                      'stepped_shaft_screen.py','shaft.py']
        elif task=='functional_clearance':
            from .functional_clearance import search
            sources+=['functional_clearance.py']
        elif task=='rotor_modal':
            from .rotor_modal import search
            sources+=['rotor_modal.py','backends.py','workers/ross_rotor.py']
        elif task=='symbolic_crosscheck':
            from .symbolic import search
            sources+=['symbolic.py','forward.py','planar.py']
        elif task=='complementary_checks':
            from .complementary import search
            sources+=['complementary.py','backends.py','workers/opt_tools.py','stage.py','shaft.py','drivetrain.py','planar.py']
        elif task=='stage_moo':
            from .moo import search
            sources+=['moo.py','complementary.py','backends.py','workers/pymoo_loop.py','stage.py','shaft.py','drivetrain.py']
        elif task=='ir_refine':
            from .ir_refine import search
            sources+=['ir_refine.py','ir.py','planar.py','speed_ratio.py','rotary_support.py']
        elif task=='ir_search':
            from .ir import search
            sources+=['ir.py','planar.py','speed_ratio.py','rotary_support.py']
        elif task=='load_feedback':
            from .load_feedback import search
            sources+=['load_feedback.py','assembly.py','compiler.py','graph_search.py','drivetrain.py','stage.py','shaft.py','actuation.py','drive_limits.py','forward.py','planar.py']
        elif task=='collision_sweep':
            from .collision import search
            sources+=['collision.py','backends.py','workers/fcl_sweep.py']
        else:
            from .assembly import search
            sources+=['assembly.py','beam_fem.py','compiler.py','drivetrain.py','graph_search.py','stage.py','shaft.py','actuation.py','drive_limits.py','forward.py','planar.py']
        result=search(request['spec'],stage) if task in ARTIFACT_TASKS else search(request['spec'])
        if task in ('fourbar_integrated','compiled_chain') and result['winner'] is not None:
            step=export_winner(result,stage/'cad')
            step['path']='cad/assembly.step'
            result['step']=step
        (stage/'result.json').write_bytes(canonical(result))
        artifacts={p.relative_to(stage).as_posix():digest(p.read_bytes()) for p in sorted(stage.rglob('*')) if p.is_file()}
        manifest={'schema_version':1,'task':task,'status':result['summary']['status'] if task in SUMMARY_TASKS else {'planar_graph':'graph_solved','forward_graph':'trajectory_solved','beam_fem':'beam_solved'}.get(task,'candidate_found' if result['winner'] is not None else 'no_candidate'),
                  'python':platform.python_version(),'platform':platform.system(),'backend':result.get('backend',{}),
                  'source_sha256':{name:digest((Path(__file__).parent/name).read_bytes()) for name in sources},
                  'artifacts_sha256':artifacts,'limitations':result['limitations']}
        (stage/'manifest.json').write_bytes(canonical(manifest))
        if output.exists() or output.is_symlink(): raise FileExistsError('Run folder already exists')
        os.rename(stage,output)
    return manifest


def verify(output):
    output=Path(output)
    manifest=json.loads((output/'manifest.json').read_bytes())
    artifacts=manifest['artifacts_sha256']
    if not isinstance(artifacts,dict) or not {'request.json','result.json'} <= artifacts.keys():
        raise ValueError('Expected artifact hashes for request.json and result.json')
    # Older Windows manifests used native separators. Never transform file contents.
    expected={name.replace('\\','/'):value for name,value in artifacts.items()}
    if len(expected)!=len(artifacts):
        raise ValueError('Duplicate artifact paths after separator conversion')
    actual={p.relative_to(output).as_posix():digest(p.read_bytes()) for p in sorted(output.rglob('*')) if p.is_file() and p!=output/'manifest.json'}
    return {'valid':actual==expected,'missing':sorted(set(expected)-set(actual)),
            'unexpected':sorted(set(actual)-set(expected)),'modified':sorted(k for k in set(actual)&set(expected) if actual[k]!=expected[k])}


def main():
    p=argparse.ArgumentParser(); sub=p.add_subparsers(dest='command',required=True)
    run=sub.add_parser('execute'); run.add_argument('request',type=Path); run.add_argument('--out',type=Path,required=True)
    check=sub.add_parser('verify'); check.add_argument('output',type=Path)
    a=p.parse_args()
    try:
        result=execute(json.loads(a.request.read_text()),a.out) if a.command=='execute' else verify(a.output)
    except (ValueError,TypeError,KeyError,OSError,ImportError,RuntimeError) as exc:
        print(json.dumps({'error':type(exc).__name__,'message':str(exc)}),file=sys.stderr); return 2
    print(canonical(result).decode(),end='')
    return 1 if a.command=='verify' and not result['valid'] else 0


if __name__=='__main__': sys.exit(main())
