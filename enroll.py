"""Draft a project lock entry without executing the candidate archive."""
import argparse
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import digest, require, LEAN, PROJECTS

def entry(a):
    require(re.fullmatch('[A-Za-z][A-Za-z0-9_-]*',a.key) and a.key not in PROJECTS,'invalid or existing key')
    require(re.fullmatch('[0-9a-f]{40}',a.commit),'full commit required')
    require(all(re.fullmatch(r'[A-Za-z0-9_\\.]+',s) for s in a.targets),'bad target name')
    prefix=a.prefix.rstrip('/')+'/' if a.prefix else ''
    files={}
    with ZipFile(a.archive) as z:
        for info in z.infolist():
            name=info.filename
            if info.is_dir():
                continue
            require(name.startswith(prefix),'mixed archive prefixes')
            rel=name[len(prefix):]
            require(rel and not any(s in ('','.','..')for s in rel.split('/')) and not re.search(r'[:\\]',rel),'bad path')
            require(rel.casefold() not in {n.casefold() for n in files},'duplicate path')
            require(not rel.endswith(('.olean','.ilean','.dll','.dylib','.so')),'prebuilt object')
            files[rel]=digest(z.read(info))
        version=z.read(prefix+'lean-toolchain').decode().strip().split(':v')[-1]
        require(version in LEAN,'requires another Lean adapter')
        manifest='lake-manifest.json'
        deps=json.loads(z.read(prefix+manifest))['packages'] if manifest in files else []
        require('Audit.lean' in files,'provide an Audit.lean with #print axioms')
    return {a.key:dict(title=a.title,repo=a.repo,commit=a.commit,doi=a.doi,previous=a.prior,
            archive_sha256=digest(a.archive.read_bytes()),prefix=prefix,version=version,
            mathlib=bool(deps),exclude=a.exclude,targets=a.targets,
            expected_declarations=a.declarations,files=files,finite=[])}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('key')
    p.add_argument('archive',type=Path)
    p.add_argument('--title',required=True)
    p.add_argument('--repo',required=True)
    p.add_argument('--commit',required=True)
    p.add_argument('--doi',default='')
    p.add_argument('--prior',default='unrated')
    p.add_argument('--prefix',default='')
    p.add_argument('--declarations',type=int)
    p.add_argument('--exclude',nargs='*',default=['Replay','Audit'])
    p.add_argument('--targets',nargs='+',required=True)
    print(json.dumps(entry(p.parse_args()),ensure_ascii=False,indent=2))
