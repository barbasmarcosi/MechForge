import argparse,json
from pathlib import Path
from .fourbar import synthesize
p=argparse.ArgumentParser(); p.add_argument('spec',type=Path); p.add_argument('--output',type=Path); a=p.parse_args()
result=json.dumps(synthesize(json.loads(a.spec.read_text())),indent=2,allow_nan=False)+'\n'
if a.output: a.output.write_text(result)
else: print(result,end='')
