"""Illustrative isolated driven shaft load case derived from an E012 stage report."""


def example(gear, rpm=180.):
    ft=gear['factored_tangential_force_n']; fr=gear['factored_radial_force_n']; torque=ft*gear['pitch_radius_m'][1]
    return dict(schema_version=1,span_m=.03,young_pa=200e9,rpm=rpm,life_hours=10000.,samples=100,
                radial_loads=[dict(x_m=.015,force_n=[ft,fr])],torques=[dict(x_m=0.,torque_nm=torque),dict(x_m=.015,torque_nm=-torque)],
                diameters_m=[.004,.005,.006,.008],limits=dict(max_von_mises_pa=100e6,max_deflection_m=20e-6,max_refinement_m=1e-8))
