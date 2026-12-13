import math, numpy as np, fcl
def icosphere(r, n, c):
    # UV sphere
    V=[];F=[]
    for i in range(n+1):
        th=math.pi*i/n
        for j in range(2*n):
            ph=2*math.pi*j/(2*n); V.append((c[0]+r*math.sin(th)*math.cos(ph),c[1]+r*math.sin(th)*math.sin(ph),c[2]+r*math.cos(th)))
    for i in range(n):
        for j in range(2*n):
            a=i*2*n+j; b=i*2*n+(j+1)%(2*n); c_=(i+1)*2*n+j; d=(i+1)*2*n+(j+1)%(2*n)
            F+= [(a,c_,b),(b,c_,d)]
    return np.array(V),np.array(F)
def bvh(V,F):
    m=fcl.BVHModel(); m.beginModel(len(V),len(F)); m.addSubModel(V,F); m.endModel(); return m
def Rz(t): c,s=math.cos(t),math.sin(t); return np.array([[c,-s,0],[s,c,0],[0,0,1.]])
V,F=icosphere(1.,64,(5,0,0)); mov=bvh(V,F)
V2,F2=icosphere(1.,64,(5*math.cos(math.pi/3),5*math.sin(math.pi/3),0)); fix=bvh(V2,F2)
exact=(math.pi/3-2*math.asin(0.2))/(math.pi/2)
for mt in ('CCDM_LINEAR','CCDM_SCREW'):
  for st in ('CCDC_NAIVE','CCDC_CONSERVATIVE_ADVANCEMENT'):
    a=fcl.CollisionObject(mov,fcl.Transform(Rz(0),np.zeros(3))); b=fcl.CollisionObject(fix,fcl.Transform())
    req=fcl.ContinuousCollisionRequest(num_max_iterations=100, toc_err=1e-6, ccd_motion_type=getattr(fcl.CCDMotionType,mt), ccd_solver_type=getattr(fcl.CCDSolverType,st))
    res=fcl.ContinuousCollisionResult()
    fcl.continuousCollide(a,fcl.Transform(Rz(math.pi/2),np.zeros(3)),b,fcl.Transform(),req,res)
    print(mt,st,res.is_collide,res.time_of_contact,'exact',exact)
# the same, but end angle before contact (no collision expected)
for mt in ('CCDM_LINEAR','CCDM_SCREW'):
    a=fcl.CollisionObject(mov,fcl.Transform()); b=fcl.CollisionObject(fix,fcl.Transform())
    req=fcl.ContinuousCollisionRequest(num_max_iterations=100, toc_err=1e-6, ccd_motion_type=getattr(fcl.CCDMotionType,mt), ccd_solver_type=fcl.CCDSolverType.CCDC_CONSERVATIVE_ADVANCEMENT)
    res=fcl.ContinuousCollisionResult(); fcl.continuousCollide(a,fcl.Transform(Rz(0.6),np.zeros(3)),b,fcl.Transform(),req,res); print('short',mt,res.is_collide,res.time_of_contact)
