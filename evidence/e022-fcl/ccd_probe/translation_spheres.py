import math, time, numpy as np, fcl
# 1) primitive tunneling: sphere r=1 moving from x=-5 to x=+5 past sphere r=1 at origin; endpoints separated
def T(R=np.eye(3),t=(0,0,0)): return fcl.Transform(np.array(R,float),np.array(t,float))
for mt in ('CCDM_TRANS','CCDM_LINEAR','CCDM_SCREW'):
  for st in ('CCDC_NAIVE','CCDC_CONSERVATIVE_ADVANCEMENT','CCDC_RAY_SHOOTING','CCDC_POLYNOMIAL_SOLVER'):
    a=fcl.CollisionObject(fcl.Sphere(1.),T(t=(-5,0,0))); b=fcl.CollisionObject(fcl.Sphere(1.),T())
    req=fcl.ContinuousCollisionRequest(num_max_iterations=10, toc_err=1e-4, ccd_motion_type=getattr(fcl.CCDMotionType,mt), ccd_solver_type=getattr(fcl.CCDSolverType,st))
    res=fcl.ContinuousCollisionResult()
    try:
        toc=fcl.continuousCollide(a,T(t=(5,0,0)),b,T(),req,res); print(mt,st,res.is_collide,res.time_of_contact,toc)
    except Exception as e: print(mt,st,'ERR',e)
