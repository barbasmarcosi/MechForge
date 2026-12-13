"""Synthetic inputs; no commercial motor or gear ratings implied."""
from .compiler_examples import requirements


def example():
    b=requirements(.2,2.); b['max_stages']=1; b['radius_options_m']=[.02]; b['converters']=['slider_crank']
    return dict(schema_version=1,compiler=b,startup_case='loaded',
                motors=[dict(id='small',stall_torque_nm=.65,no_load_rpm=180,continuous_torque_nm=.35,brake_torque_nm=.3,gain_nms=.6,rotor_inertia_kg_m2=.00005),
                        dict(id='large',stall_torque_nm=2.,no_load_rpm=300,continuous_torque_nm=1.,brake_torque_nm=1.,gain_nms=.3,rotor_inertia_kg_m2=.0002)],
                gear=dict(modules_m=[.0005,.001,.0015],driven_teeth=[12,18,20],max_center_distance_m=.05,min_contact_ratio=1.3,bore_m=.004,min_rim_m=.001,allowable_mesh_force_n=200.,service_factor=1.5),
                startup=dict(dt_s=.001,duration_s=.12,min_revolutions=.1,speed_tolerance_fraction=.25,max_energy_error_j=.001,max_refinement_rpm=.1,max_refinement_revolutions=.001))
