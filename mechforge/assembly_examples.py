from .physical_examples import example


def request():
    p=example(); support=dict(span_m=.03,young_pa=200e9,life_hours=10000.,samples=100,limits=dict(max_von_mises_pa=100e6,max_deflection_m=20e-6,max_refinement_m=1e-8))
    return dict(schema_version=1,compiler=p['compiler'],radius_m=.02,rod_m=.06,ratios=[-2],gear={**p['gear'],'modules_m':[.0005],'driven_teeth':[18]},diameters_m=[.004,.005],shaft=dict(driver=support,driven=support),geometry=dict(density_kg_m3=7850.,gear_width_m=.004,shaft_length_m=.03),motor=p['motors'][1],startup_case=p['startup_case'],startup=p['startup'])
