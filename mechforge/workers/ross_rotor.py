"""Standalone ROSS worker (structural profile): rotor modal analysis, Campbell diagram, critical speeds.

Request: {shaft: {length_m, diameter_m, elements, young_pa, poisson, density_kg_m3,
                  shear_effects, rotary_inertia, gyroscopic},
          disks: [{node, width_m, inner_diameter_m, outer_diameter_m} | {node, mass_kg, Id_kg_m2, Ip_kg_m2}],
          bearings: [{node, stiffness_n_m, damping_n_s_m}],
          modes, campbell_speeds_rad_s, campbell_frequencies}
SI throughout; ROSS results are reported in rad/s.
"""
import json
import sys
import time


def main():
    spec = json.load(sys.stdin)
    t0 = time.time()
    import os
    # ROSS's optional ccp dependency prints a REFPROP notice from native code on fd 1 at import;
    # route fd 1 to stderr while ROSS runs so stdout carries only the JSON result.
    sys.stdout.flush(); saved = os.dup(1); os.dup2(2, 1)
    try:
        out = run(spec)
    finally:
        sys.stdout.flush(); os.dup2(saved, 1); os.close(saved)
    out['wall_time_s'] = time.time() - t0
    print(json.dumps(out))
    sys.stdout.flush(); sys.stderr.flush()
    os._exit(0)  # skip interpreter teardown, where the same dependency prints to fd 1 again


def run(spec):
    import numpy as np
    import ross as rs
    s = spec['shaft']
    mat = rs.Material(name='MF', rho=s['density_kg_m3'], E=s['young_pa'], Poisson=s['poisson'])
    n = s['elements']
    shaft = [rs.ShaftElement(L=s['length_m'] / n, idl=0., odl=s['diameter_m'], material=mat,
                             shear_effects=s['shear_effects'], rotary_inertia=s['rotary_inertia'],
                             gyroscopic=s['gyroscopic']) for _ in range(n)]
    disks = []
    for d in spec['disks']:
        if 'mass_kg' in d:
            disks.append(rs.DiskElement(n=d['node'], m=d['mass_kg'], Id=d['Id_kg_m2'], Ip=d['Ip_kg_m2']))
        else:
            disks.append(rs.DiskElement.from_geometry(n=d['node'], material=mat, width=d['width_m'],
                                                      i_d=d['inner_diameter_m'], o_d=d['outer_diameter_m']))
    bearings = [rs.BearingElement(n=b['node'], kxx=b['stiffness_n_m'], cxx=b['damping_n_s_m']) for b in spec['bearings']]
    rotor = rs.Rotor(shaft, disks, bearings)
    modal = rotor.run_modal(speed=0., num_modes=2 * spec['modes'])
    out = {'rotor_mass_kg': float(rotor.m), 'disk_mass_kg': [float(d.m) for d in disks],
           'disk_Id_kg_m2': [float(d.Id) for d in disks], 'disk_Ip_kg_m2': [float(d.Ip) for d in disks],
           'modal_speed0': {'wn_rad_s': [float(x) for x in modal.wn], 'wd_rad_s': [float(x) for x in modal.wd],
                            'whirl': [str(x) for x in modal.whirl_direction()] if callable(getattr(modal, 'whirl_direction', None)) else None}}
    speeds = np.array(spec['campbell_speeds_rad_s'], dtype=float)
    camp = rotor.run_campbell(speeds, frequencies=spec['campbell_frequencies'])
    out['campbell'] = {'speeds_rad_s': speeds.tolist(), 'wd_rad_s': np.asarray(camp.wd).tolist(),
                       'whirl_values': np.asarray(camp.whirl_values).tolist()}
    crit = rotor.run_critical_speed(num_modes=2 * spec['modes'])
    out['critical_speeds'] = {'wn_rad_s': [float(x) for x in np.atleast_1d(crit.wn())],
                              'whirl_direction': [str(x) for x in np.atleast_1d(crit.whirl_direction())]
                              if callable(getattr(crit, 'whirl_direction', None)) else None}
    from importlib import metadata
    out['backend'] = {'ross': rs.__version__, 'numpy': np.__version__, 'python': sys.version.split()[0],
                      'scipy': metadata.version('scipy')}
    return out


if __name__ == '__main__':
    main()
