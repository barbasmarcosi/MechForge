"""Optional CadQuery adapter: rigid link plates and a pose snapshot; mm."""
import argparse, json, math
from pathlib import Path
from .fourbar import Design


def export(design, output, theta=0.0, width=16.0, thickness=5.0, hole=6.0, gap=1.0):
    import cadquery as cq
    if not all(math.isfinite(v) for v in (theta,width,thickness,hole,gap)) or not (0<hole<width and thickness>0 and gap>=0):
        raise ValueError('Invalid plate parameters')
    a,b,_,_=design.pose(math.radians(theta))
    o=(0.,0.); g=(design.ground,0.)
    links={'ground':(o,g), 'crank':(o,a), 'coupler':(a,b), 'rocker':(g,b)}
    output=Path(output); output.mkdir(parents=True,exist_ok=True)
    solids=[]; report={}
    for index,(name,(start,end)) in enumerate(links.items()):
        length=math.dist(start,end)
        if length<=hole: raise ValueError('Holes overlap')
        local=(cq.Workplane('XY').slot2D(length+width,width).extrude(thickness)
               .faces('>Z').workplane().pushPoints([(-length/2,0),(length/2,0)]).hole(hole).val())
        angle=math.degrees(math.atan2(end[1]-start[1],end[0]-start[0]))
        z=index*(thickness+gap)
        solid=local.rotate((0,0,0),(0,0,1),angle).translate(((start[0]+end[0])/2,(start[1]+end[1])/2,z))
        expected=(length*width+math.pi*width**2/4-math.pi*hole**2/2)*thickness
        path=output/(name+'.step'); cq.exporters.export(solid,str(path))
        loaded=cq.importers.importStep(str(path)).val()
        centers=[]
        for face in loaded.Faces():
            if face.geomType()=='CYLINDER':
                cyl=face._geomAdaptor().Cylinder()
                if abs(cyl.Radius()-hole/2)<1e-6:
                    loc=cyl.Location(); direction=cyl.Axis().Direction()
                    if abs(abs(direction.Z())-1)>1e-6: raise RuntimeError('Hole axis is not vertical')
                    centers.append((loc.X(),loc.Y()))
        if not loaded.isValid() or abs(loaded.Volume()-expected)>1e-5*expected or len(centers)!=2 or any(min(math.dist(p,q) for q in centers)>1e-6 for p in (start,end)):
            raise RuntimeError('STEP roundtrip geometry mismatch: '+name)
        report[name]={'center_distance_mm':length,'volume_mm3':loaded.Volume(),'hole_centers_mm':centers,'z_mm':z}
        solids.append(solid)
    compound=cq.Compound.makeCompound(solids)
    path=output/'assembly.step'; cq.exporters.export(compound,str(path))
    loaded=cq.importers.importStep(str(path)).val()
    if not loaded.isValid() or len(loaded.Solids())!=4 or abs(loaded.Volume()-sum(x['volume_mm3'] for x in report.values()))>1e-4:
        raise RuntimeError('Assembly roundtrip mismatch')
    result={'backend':'CadQuery '+cq.__version__,'theta_deg':theta,'design_mm':design.__dict__,'plate_mm':{'width':width,'thickness':thickness,'hole_diameter':hole,'layer_gap':gap},'links':report,'assembly_solids':len(loaded.Solids()),'limitations':['Static pose only; plates on separate Z layers. No pins, spacers, physical joints, collision sweep, loads or fabrication validation.']}
    (output/'report.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    return result


def main():
    p=argparse.ArgumentParser(); p.add_argument('result',type=Path); p.add_argument('output',type=Path); p.add_argument('--theta',type=float,default=0); a=p.parse_args()
    candidate=json.loads(a.result.read_text())['candidates'][0]
    print(json.dumps(export(Design(**candidate['design_mm']),a.output,a.theta),indent=2))

if __name__=='__main__': main()
