"""Example graph factories; the solver itself knows no mechanism families."""
import math


def body(name,x,y,t,m,I):
    return dict(id=name,pose=[x,y,t],mass_kg=m,inertia_kg_m2=I)


def joint(kind,a,b,pa,pb,**kw):
    return dict(kind=kind,a=a,b=b,anchor_a_m=pa,anchor_b_m=pb,**kw)


def spec(bodies,joints,loads=()):
    return dict(schema_version=1,bodies=bodies,joints=joints,driver_body='crank',length_scale_m=.1,gravity_m_s2=[0,-9.81],loads=list(loads))


def fourbar(g=.1,c=.025,p=.11,r=.055):
    d=g-c; x=(p*p-r*r+d*d)/(2*d); y=math.sqrt(p*p-x*x); bx=c+x
    return spec([body('crank',c/2,0,0,.05,.05*c*c/12),body('coupler',(c+bx)/2,y/2,math.atan2(y,x),.12,.12*p*p/12),body('rocker',(g+bx)/2,y/2,math.atan2(y,bx-g),.08,.08*r*r/12)],
                [joint('revolute','ground','crank',[0,0],[-c/2,0]),joint('revolute','crank','coupler',[c/2,0],[-p/2,0]),joint('revolute','coupler','rocker',[p/2,0],[r/2,0]),joint('revolute','ground','rocker',[g,0],[-r/2,0])])


def reciprocation(kind,r=.02,L=.06):
    bodies=[body('crank',r/2,0,0,.05,.05*r*r/12)]; joints=[joint('revolute','ground','crank',[0,0],[-r/2,0])]
    if kind=='slider_crank':
        bodies.append(body('rod',r+L/2,0,0,.08,.08*L*L/12)); x=r+L
        joints.extend([joint('revolute','crank','rod',[r/2,0],[-L/2,0]),joint('revolute','rod','slider',[L/2,0],[0,0])])
    elif kind=='scotch_yoke':
        x=r; joints.append(joint('point_on_line','slider','crank',[0,0],[r/2,0],axis_a=[0,1]))
    else: raise ValueError('Unknown example')
    bodies.append(body('slider',x,0,0,.1,1e-5)); joints.append(joint('prismatic','ground','slider',[0,0],[0,0],axis_a=[1,0],relative_angle_rad=0))
    return spec(bodies,joints,[dict(body='slider',wrench_com=[15,0,0])])


def geared_yoke():
    s=reciprocation('scotch_yoke'); s['bodies'][0]['id']='driven'; s['bodies'].insert(0,body('crank',.11,0,0,.04,2e-5))
    for j in s['joints']:
        for side in ('a','b'):
            if j[side]=='crank': j[side]='driven'
    s['joints'].extend([joint('revolute','ground','crank',[.1,0],[-.01,0]),dict(kind='angle_ratio',a='crank',b='driven',ratio=-2.,offset_rad=0.)])
    return s
