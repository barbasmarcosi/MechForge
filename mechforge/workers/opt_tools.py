"""Standalone worker for the optimization profile (pymoo, SALib, OpenMDAO, NetworkX, python-control).

Request: {"jobs": [{"kind": ..., ...}, ...]}; one result per job, in order.
Kinds:
  pymoo_table      NSGA-II over a tabulated integer design space (objectives evaluated natively by the caller)
  salib_sample     Saltelli sample for a named list of uniform bounds
  salib_analyze    Sobol indices for model outputs evaluated by the caller on that sample
  salib_ishigami   SALib run on the Ishigami function (analytic indices are known)
  openmdao_shaft   minimum shaft diameter under stress and deflection limits, with analytic partials
  graph_mobility   topology of a planar joint graph: connectivity, independent loops, Gruebler count
  control_pi_speed PI speed loop on J s + b; poles and step response
SI throughout. The worker imports nothing from MechForge.
"""
import json
import math
import sys
import time


def pymoo_table(job):
    import numpy as np
    from pymoo.algorithms.moo.nsga2 import NSGA2
    from pymoo.core.problem import ElementwiseProblem
    from pymoo.operators.crossover.sbx import SBX
    from pymoo.operators.mutation.pm import PM
    from pymoo.operators.repair.rounding import RoundingRepair
    from pymoo.operators.sampling.rnd import IntegerRandomSampling
    from pymoo.optimize import minimize
    shape = job['shape']; table = {tuple(r['index']): r for r in job['table']}
    seen = set()

    class Table(ElementwiseProblem):
        def __init__(self):
            super().__init__(n_var=len(shape), n_obj=2, n_ieq_constr=1, xl=0, xu=[s - 1 for s in shape], vtype=int)

        def _evaluate(self, x, out, *args, **kwargs):
            key = tuple(int(v) for v in x); seen.add(key); r = table[key]
            out['F'] = r['objectives']; out['G'] = [0. if r['feasible'] else 1.]

    runs = []
    for seed in job['seeds']:
        seen.clear()
        alg = NSGA2(pop_size=job['pop_size'], sampling=IntegerRandomSampling(),
                    crossover=SBX(prob=1.0, eta=3.0, vtype=float, repair=RoundingRepair()),
                    mutation=PM(prob=1.0, eta=3.0, vtype=float, repair=RoundingRepair()), eliminate_duplicates=True)
        res = minimize(Table(), alg, ('n_gen', job['n_gen']), seed=seed, verbose=False)
        X = [] if res.X is None else np.atleast_2d(res.X).astype(int).tolist()
        runs.append({'seed': seed, 'front_index': sorted(X), 'unique_evaluations': len(seen),
                     'function_evaluations': int(res.algorithm.evaluator.n_eval)})
    return {'runs': runs}


def salib_sample(job):
    from SALib.sample import sobol
    problem = {'num_vars': len(job['names']), 'names': job['names'], 'bounds': job['bounds']}
    X = sobol.sample(problem, job['n'], calc_second_order=False, seed=job['seed'])
    return {'problem': problem, 'X': X.tolist()}


def salib_analyze(job):
    import numpy as np
    from SALib.analyze import sobol
    out = {}
    for name, y in job['outputs'].items():
        s = sobol.analyze(job['problem'], np.array(y), calc_second_order=False, seed=job['seed'], print_to_console=False)
        out[name] = {k: [float(v) for v in s[k]] for k in ('S1', 'S1_conf', 'ST', 'ST_conf')}
    return out


def salib_ishigami(job):
    import numpy as np
    from SALib.analyze import sobol as analyze
    from SALib.sample import sobol as sample
    from SALib.test_functions import Ishigami
    problem = {'num_vars': 3, 'names': ['x1', 'x2', 'x3'], 'bounds': [[-math.pi, math.pi]] * 3}
    X = sample.sample(problem, job['n'], calc_second_order=False, seed=job['seed'])
    # Independent evaluation of the Ishigami function (a=7, b=0.1) next to SALib's own.
    mine = np.sin(X[:, 0]) + 7 * np.sin(X[:, 1]) ** 2 + 0.1 * X[:, 2] ** 4 * np.sin(X[:, 0])
    theirs = Ishigami.evaluate(X)
    s = analyze.analyze(problem, mine, calc_second_order=False, seed=job['seed'], print_to_console=False)
    return {'samples': int(len(X)), 'max_abs_function_difference': float(np.max(np.abs(mine - theirs))),
            **{k: [float(v) for v in s[k]] for k in ('S1', 'S1_conf', 'ST', 'ST_conf')}}


def openmdao_shaft(job):
    import numpy as np
    import openmdao.api as om
    M, T, F, L, E = (job[k] for k in ('moment_nm', 'torque_nm', 'force_n', 'span_m', 'young_pa'))

    class Shaft(om.ExplicitComponent):
        def setup(self):
            self.add_input('d', val=job['d0_m'], units='m')
            self.add_output('stress', units='Pa'); self.add_output('deflection', units='m')
            self.declare_partials('*', 'd')

        def compute(self, i, o):
            d = i['d']
            o['stress'] = 16 * math.hypot(2 * M, math.sqrt(3) * T) / (math.pi * d ** 3)
            o['deflection'] = 64 * F * L ** 3 / (48 * E * math.pi * d ** 4)

        def compute_partials(self, i, p):
            d = i['d']
            p['stress', 'd'] = -3 * 16 * math.hypot(2 * M, math.sqrt(3) * T) / (math.pi * d ** 4)
            p['deflection', 'd'] = -4 * 64 * F * L ** 3 / (48 * E * math.pi * d ** 5)

    prob = om.Problem(reports=False)
    prob.model.add_subsystem('shaft', Shaft(), promotes=['*'])
    prob.model.add_design_var('d', lower=job['d_lower_m'], upper=job['d_upper_m'], ref=1e-3)
    prob.model.add_objective('d', ref=1e-3)
    prob.model.add_constraint('stress', upper=job['max_stress_pa'], ref=job['max_stress_pa'])
    prob.model.add_constraint('deflection', upper=job['max_deflection_m'], ref=job['max_deflection_m'])
    prob.driver = om.ScipyOptimizeDriver(optimizer='SLSQP', tol=1e-14, maxiter=200, disp=False)
    prob.setup(force_alloc_complex=True)
    prob.run_model()
    data = prob.check_partials(method='cs', out_stream=None, compact_print=True)
    worst = 0.
    for comp in data.values():
        for key, v in comp.items():
            fwd = v['J_fwd']; ref = v['J_fd']; worst = max(worst, float(np.max(np.abs(fwd - ref)) / max(1e-300, float(np.max(np.abs(ref))))))
    res = prob.run_driver()
    ok = bool(res.success) if hasattr(res, 'success') else not res  # older OpenMDAO returned 'failed'
    return {'d_opt_m': float(prob.get_val('d')[0]), 'stress_pa': float(prob.get_val('stress')[0]),
            'deflection_m': float(prob.get_val('deflection')[0]), 'driver_success': bool(ok),
            'check_partials_worst_rel_error_vs_complex_step': worst}


def graph_mobility(job):
    import networkx as nx
    removes = {'revolute': 2, 'prismatic': 2, 'point_on_line': 1, 'angle_ratio': 1}
    G = nx.MultiGraph(); G.add_nodes_from(['ground', *job['bodies']])
    for j in job['joints']:
        G.add_edge(j['a'], j['b'], kind=j['kind'])
    moving = len(job['bodies'])
    return {'connected': nx.is_connected(G), 'nodes': G.number_of_nodes(), 'edges': G.number_of_edges(),
            'independent_loops': G.number_of_edges() - G.number_of_nodes() + nx.number_connected_components(G),
            'gruebler_mobility': 3 * moving - sum(removes[j['kind']] for j in job['joints']),
            'unreachable_from_ground': sorted(set(G.nodes) - nx.node_connected_component(G, 'ground'))}


def control_pi_speed(job):
    import numpy as np
    import control as ct
    J, b, kp, ki = (job[k] for k in ('inertia_kg_m2', 'damping_n_m_s', 'kp_nm_s', 'ki_nm'))
    plant = ct.tf([1.], [J, b]); pi = ct.tf([kp, ki], [1., 0.])
    loop = ct.feedback(pi * plant, 1)
    t = np.linspace(0., job['t_end_s'], job['samples'])
    resp = ct.step_response(loop, T=t)
    gm, pm, wcg, wcp = ct.margin(pi * plant)
    return {'poles': [[float(p.real), float(p.imag)] for p in sorted(ct.poles(loop), key=lambda p: (p.real, p.imag))],
            'dc_gain': float(ct.dcgain(loop)), 't_s': t.tolist(), 'y': np.asarray(resp.outputs).ravel().tolist(),
            'phase_margin_deg': float(pm), 'phase_crossover_rad_s': float(wcp)}


KINDS = {f.__name__: f for f in (pymoo_table, salib_sample, salib_analyze, salib_ishigami, openmdao_shaft, graph_mobility, control_pi_speed)}


def main():
    spec = json.load(sys.stdin); out = []
    import importlib.metadata as md
    versions = {p: md.version(p) for p in ('numpy', 'scipy', 'pymoo', 'SALib', 'openmdao', 'networkx', 'control')}
    for job in spec['jobs']:
        t0 = time.time(); r = KINDS[job['kind']](job); r['wall_time_s'] = time.time() - t0; out.append(r)
    print(json.dumps({'versions': versions, 'results': out}))


if __name__ == '__main__':
    main()
