"""Illustrative parameterized topology library, not a manufacturing design."""
from .planar_examples import reciprocation,geared_yoke


def expr(scale=1.): return {'$param':'radius_m','scale':scale}


def library():
    templates=[]
    for name,graph in [('direct',reciprocation('scotch_yoke')),('geared',geared_yoke())]:
        crank='crank' if name=='direct' else 'driven'
        for b in graph['bodies']:
            if b['id']==crank: b['pose'][0]=expr(.5)
            if b['id']=='slider': b['pose'][0]=expr()
        for j in graph['joints']:
            if j['b']==crank and j['kind']=='revolute': j['anchor_b_m'][0]=expr(-.5)
            if j['b']==crank and j['kind']=='point_on_line': j['anchor_b_m'][0]=expr(.5)
        templates.append({'id':name,'mechanism':graph,'parameters':{'radius_m':[.015,.02,.025]},'output':{'body':'slider','axis_world':[1,0]}})
    return templates


def requirements(fast=True):
    def case(name,rpm,force,minspeed,max_torque):
        return {'id':name,'rpm':rpm,'loads':[{'body':'slider','wrench_com':[force,0,0]}],
                'limits':{'stroke_m':{'min':.039,'max':.041},'peak_speed_m_s':{'min':minspeed,'max':.5},'peak_torque_nm':{'max':max_torque}}}
    return {'schema_version':1,'samples':72,'templates':library(),'cases':[case('nominal',60,10,.2 if fast else .1,.8),case('loaded',90,15,.2 if fast else .1,.8)]}
