"""Independent geometric extrema for strict planar crank-rocker designs."""
import argparse, json, math
from itertools import product
from pathlib import Path
from .fourbar import Design


def exact_metrics(d):
    g,c,p,r=d.ground,d.crank,d.coupler,d.rocker
    if not (g>c and p>c and g-c>abs(p-r) and g+c<p+r):
        raise ValueError('Strict crank-rocker domain required')
    # At rocker extrema the crank and coupler are collinear, hence
    # distance from input pivot to output moving pivot = p+c or p-c.
    def angle(s):
        q=(g*g+r*r-s*s)/(2*g*r)
        if not -1-1e-12<=q<=1+1e-12: raise ValueError('Unreachable extremum')
        return math.degrees(math.acos(max(-1,min(1,q))))
    # Acute transmission angle: triangle between crank end and rocker pivot.
    def mu(s):
        q=(p*p+r*r-s*s)/(2*p*r)
        return math.degrees(math.acos(min(1,abs(q))))
    return {'rocker_sweep_deg':angle(p+c)-angle(p-c),
            'min_transmission_deg':min(mu(g-c),mu(g+c))}


def verify(spec, samples=360):
    accepted=[]; checked=0; excluded=0; max_error=0.; max_mu_error=0.; disagreements=[]
    def passes(m):
        return abs(m['rocker_sweep_deg']-spec['target_sweep_deg'])<=spec['tolerance_deg'] and m['min_transmission_deg']>=spec['min_transmission_deg']
    for c,p,r in product(spec['crank_options_mm'],spec['coupler_options_mm'],spec['rocker_options_mm']):
        d=Design(spec['ground_mm'],c,p,r)
        try: exact=exact_metrics(d)
        except ValueError:
            excluded+=1; continue
        sampled=d.metrics(samples); checked+=1
        max_error=max(max_error,abs(exact['rocker_sweep_deg']-sampled['rocker_sweep_deg']))
        max_mu_error=max(max_mu_error,abs(exact['min_transmission_deg']-sampled['min_transmission_deg']))
        if passes(exact)!=passes(sampled): disagreements.append(d.__dict__)
        if passes(exact): accepted.append({'design_mm':d.__dict__,**exact,'sweep_error_deg':abs(exact['rocker_sweep_deg']-spec['target_sweep_deg'])})
    accepted.sort(key=lambda x:(x['sweep_error_deg'],-x['min_transmission_deg']))
    return {'samples':samples,'checked':checked,'excluded':excluded,'exact_accepted':len(accepted),'max_sampled_sweep_error_deg':max_error,'max_transmission_error_deg':max_mu_error,'acceptance_disagreements':disagreements,'best_exact':accepted[0] if accepted else None,'limitations':['Strict ideal planar crank-rocker geometry only; independent closed-form sweep, shared physical assumptions; no physical validation.']}

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('spec',type=Path); p.add_argument('--samples',type=int,default=360); a=p.parse_args()
    print(json.dumps(verify(json.loads(a.spec.read_text()),a.samples),indent=2,allow_nan=False))
