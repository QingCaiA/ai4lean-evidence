"""Optional network bootstrap for the locked Mathlib dependencies; run in a clean directory."""
from pathlib import Path
import sys
import argparse
import json
import subprocess
import shutil
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import PROJECTS, extract, require

def prepare(dst,lake,additional=()):
    require(not dst.exists(),'select an unused dependency directory')
    dst.mkdir(parents=True)
    extract('R04',PROJECTS['R04'],dst)
    f=dst/'lake-manifest.json'
    original=json.loads(f.read_bytes())
    require(len(original['packages'])==9,'wrong dependency count')
    tool=shutil.which(lake)
    require(tool,'Lake not installed')
    # Keep the job within hosted disk limits. Cache.get follows transitive imports.
    modules=set(additional)
    for key,cfg in PROJECTS.items():
        if cfg['mathlib']:
            report=Path(__file__).resolve().parent/'receipts'/key/'kernel.json'
            modules.update(n for n in json.loads(report.read_bytes())['direct_external_imports']
                           if n.startswith('Mathlib.'))
    require(modules,'empty cache scope')
    subprocess.run([str(Path(tool).absolute()),'exe','cache','get',*sorted(modules)],cwd=dst,check=True)
    require(original==json.loads(f.read_bytes()),'dependency lock changed')
    print('Use --packages',dst/'.lake/packages')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory',type=Path)
    p.add_argument('--lake',default='lake')
    a=p.parse_args()
    prepare(a.directory.resolve(),a.lake)
