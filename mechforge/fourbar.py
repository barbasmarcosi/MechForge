"""Planar four-bar kinematics, open assembly branch, millimetres/radians."""
from dataclasses import dataclass
from math import acos, atan2, cos, hypot, isfinite, pi, sin, sqrt
from itertools import product

@dataclass(frozen=True)
class Design:
    ground: float
    crank: float
    coupler: float
    rocker: float

    def __post_init__(self):
        if not all(isfinite(v) and v > 0 for v in (self.ground,self.crank,self.coupler,self.rocker)):
            raise ValueError('Link lengths must be positive finite values')

    def pose(self, theta):
        ax, ay = self.crank*cos(theta), self.crank*sin(theta)
        dx, dy = self.ground-ax, -ay
        d = hypot(dx,dy)
        if d <= 1e-9 or d >= self.coupler+self.rocker or d <= abs(self.coupler-self.rocker):
            raise ValueError('No non-singular assembly')
        x = (self.coupler**2-self.rocker**2+d*d)/(2*d)
        h = sqrt(max(0,self.coupler**2-x*x))
        bx, by = ax+(x*dx-h*dy)/d, ay+(x*dy+h*dx)/d
        angle = atan2(by,bx-self.ground)
        mu = acos(max(-1,min(1,((ax-bx)*(self.ground-bx)+(ay-by)*(-by))/(self.coupler*self.rocker))))
        return (ax,ay),(bx,by),angle,min(mu,pi-mu)

    def metrics(self, samples=720):
        # Exact feasibility for a complete input rotation (strict triangle inequalities).
        if abs(self.ground-self.crank) <= abs(self.coupler-self.rocker) or self.ground+self.crank >= self.coupler+self.rocker:
            raise ValueError('Full rotation not feasible without singularity')
        if samples < 4: raise ValueError('At least four samples required')
        angles=[]; prev=None
        for i in range(samples+1):
            a=self.pose(2*pi*i/samples)[2]
            if prev is not None: a=prev+(a-prev+pi)%(2*pi)-pi
            angles.append(a); prev=a
        # Minimum acute transmission angle attained at an extreme centre distance.
        def transmission(d):
            c=(self.coupler**2+self.rocker**2-d*d)/(2*self.coupler*self.rocker)
            return acos(min(1,abs(c))) * 180/pi
        return {'rocker_sweep_deg':(max(angles)-min(angles))*180/pi,
                'min_transmission_deg':min(transmission(abs(self.ground-self.crank)),transmission(self.ground+self.crank)),
                'output_net_rotation_deg':(angles[-1]-angles[0])*180/pi}

def synthesize(spec):
    target=spec['target_sweep_deg']; tolerance=spec['tolerance_deg']; min_mu=spec['min_transmission_deg']
    if not all(isfinite(v) for v in (target,tolerance,min_mu)) or not (0<target<180 and tolerance>=0 and 0<min_mu<=90):
        raise ValueError('Invalid constraints')
    if any(not spec[k] for k in ('crank_options_mm','coupler_options_mm','rocker_options_mm')): raise ValueError('Empty search domain')
    accepted=[]; examined=0; feasible=0
    for c,p,r in product(spec['crank_options_mm'],spec['coupler_options_mm'],spec['rocker_options_mm']):
        design=Design(spec['ground_mm'],c,p,r); examined+=1
        try: metrics=design.metrics(samples=360)
        except ValueError: continue
        if abs(metrics['output_net_rotation_deg'])>1e-6: continue
        feasible+=1
        error=abs(metrics['rocker_sweep_deg']-target)
        if error<=tolerance and metrics['min_transmission_deg']>=min_mu:
            accepted.append({'design_mm':design.__dict__,**metrics,'sweep_error_deg':error})
    accepted.sort(key=lambda x:(x['sweep_error_deg'],-x['min_transmission_deg']))
    return {'examined':examined,'kinematically_feasible_rockers':feasible,'accepted_count':len(accepted),'candidates':accepted,'limitations':['Rigid planar ideal linkage; one assembly branch.','Sweep estimated by angular sampling; no loads, collision, tolerances, manufacturing or physical safety checks.']}
