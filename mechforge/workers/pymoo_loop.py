"""Interactive pymoo worker (optimization profile): NSGA-II on an integer grid, objectives from the caller.

Protocol, one JSON object per line. The caller writes the job first:
  {"shape": [n1, n2, ...], "seeds": [...], "pop_size": int, "n_gen": int}
then, for every population pymoo asks for, the worker writes
  {"type": "evaluate", "seed": s, "X": [[i1, i2, ...], ...]}
and the caller answers {"F": [[f1, f2], ...], "G": [[g], ...]} (G <= 0 means feasible).
At the end the worker writes {"type": "done", "runs": [...], "backend": {...}}.
pymoo sees only grid indices and the numbers the caller returns; the worker imports nothing from MechForge.
"""
import json
import os
import sys


def main():
    proto = os.fdopen(os.dup(1), 'w', buffering=1)
    os.dup2(2, 1)  # anything a library prints goes to stderr, not into the protocol
    sys.stdout = sys.stderr
    job = json.loads(sys.stdin.readline())
    import numpy as np
    import pymoo
    from pymoo.algorithms.moo.nsga2 import NSGA2
    from pymoo.core.evaluator import Evaluator
    from pymoo.core.problem import Problem
    from pymoo.operators.crossover.sbx import SBX
    from pymoo.operators.mutation.pm import PM
    from pymoo.operators.repair.rounding import RoundingRepair
    from pymoo.operators.sampling.rnd import IntegerRandomSampling
    from pymoo.problems.static import StaticProblem
    shape = job['shape']
    problem = Problem(n_var=len(shape), n_obj=2, n_ieq_constr=1, xl=0, xu=[s - 1 for s in shape], vtype=int)
    runs = []
    for seed in job['seeds']:
        alg = NSGA2(pop_size=job['pop_size'], sampling=IntegerRandomSampling(),
                    crossover=SBX(prob=1.0, eta=3.0, vtype=float, repair=RoundingRepair()),
                    mutation=PM(prob=1.0, eta=3.0, vtype=float, repair=RoundingRepair()), eliminate_duplicates=True)
        alg.setup(problem, termination=('n_gen', job['n_gen']), seed=seed, verbose=False)
        asked = 0
        while alg.has_next():
            pop = alg.ask()
            X = np.asarray(pop.get('X')).astype(int)
            proto.write(json.dumps({'type': 'evaluate', 'seed': seed, 'X': X.tolist()}) + '\n')
            reply = json.loads(sys.stdin.readline())
            F = np.array(reply['F'], dtype=float); G = np.array(reply['G'], dtype=float)
            Evaluator().eval(StaticProblem(problem, F=F, G=G), pop)
            alg.tell(infills=pop); asked += len(X)
        res = alg.result()
        front = [] if res.X is None else np.atleast_2d(res.X).astype(int).tolist()
        runs.append({'seed': seed, 'front_index': sorted(front), 'asked': asked, 'generations': int(alg.n_gen - 1)})
    proto.write(json.dumps({'type': 'done', 'runs': runs,
                            'backend': {'pymoo': pymoo.__version__, 'numpy': np.__version__, 'python': sys.version.split()[0]}}) + '\n')


if __name__ == '__main__':
    main()
