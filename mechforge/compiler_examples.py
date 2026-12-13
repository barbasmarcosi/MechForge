"""Illustrative requirements, not user-specified materials or loads."""


def requirements(min_speed=.4,torque=2.):
    def case(name,rpm,force):
        return {'id':name,'rpm':rpm,'loads':[{'body':'slider','wrench_com':[force,0,0]}],
                'limits':{'stroke_m':{'min':.039,'max':.041},'peak_speed_m_s':{'min':min_speed},'peak_torque_nm':{'max':torque}}}
    return {'schema_version':1,'samples':72,'max_stages':2,'stage_ratios':[-2],
            'radius_options_m':[.015,.02],'rod_options_m':[.06],'converters':['yoke','slider_crank'],
            'geometry':{'density_kg_m3':2700.,'link_width_m':.012,'link_thickness_m':.003,'hole_m':.006,
                        'slider_width_m':.024,'slider_height_m':.02,'slider_thickness_m':.004,
                        'slot_width_m':.006,'slot_margin_m':.005,'rotor_radius_m':.02,'rotor_thickness_m':.004,'shaft_spacing_m':.05},
            'cases':[case('nominal',60,10),case('loaded',90,15)]}
