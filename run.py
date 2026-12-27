"""Clean build and kernel replay, or offline verification of prior receipts."""
import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path
import shutil
import sys
import tempfile
from uuid import uuid4

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from build import PROJECTS, LOCK, build, extract, digest, require, save, stamp
from verify_stage import ALLOWED, read, finish, audit, sources

def preflight(key):
    cfg=PROJECTS[key]
    with tempfile.TemporaryDirectory() as t:
        src=Path(t)
        extract(key,cfg,src)
        sources(src,cfg)
    require(len(cfg['commit'])==40 and cfg['targets'], 'missing commit or targets')
    return cfg

def inspect_report(key, folder):
    cfg=preflight(key)
    info=read(folder/'result.json')
    require(info['project']==key and info['status']=='PASS',key+' incomplete')
    require(info['commit']==cfg['commit'] and info['doi']==cfg['doi'], 'version mismatch')
    require(info['archive']==cfg['archive_sha256'] and info['lock']==digest(LOCK.read_bytes()), 'lock drift')
    need={'build.json','compile.log','kernel.json','kernel.log','audit.log','negative.log'}
    if key=='R04':need.update({'claims.log','finite.log'})
    require(need<=info['receipts'].keys(), 'incomplete log set')
    for n,h in info['receipts'].items():
        require(Path(n).name==n and digest((folder/n).read_bytes())==h,'changed receipt: '+n)
    replay=read(folder/'kernel.json')
    b=read(folder/'build.json')
    require(b['project']==key and b['archive_sha256']==info['archive'] and b['pins']==info['dependencies']
            and b['version']==info['version'] and b['lock']==info['lock'],'provenance drift')
    require(len(b['modules'])==info['modules']==replay['modules'],'module count')
    require(info['theorems']==replay['theorems']>0,'theorem count')
    require(len(set(replay['names']))==info['declarations']==replay['declarations'],'declaration count')
    require(info['entries']==replay.get('entries',replay['declarations']),'entry count')
    require(info['skipped']==len(replay['skipped']),'skip count')
    require(info['axioms']==replay['axioms'] and set(info['axioms'])<=ALLOWED,'bad axioms')
    require(set(cfg['targets'])<=set(replay['names']),'missing target')
    baseline=read(ROOT/'milestones.json').get(key)
    if baseline:
        require((info['modules'],info['declarations'],info['theorems'])==
                (baseline['modules'],baseline['decls'],baseline['theorems']),'baseline count drift')
        require(set(baseline['extra'])<=set(replay['names']),'missing baseline declaration')
    a=audit((folder/'audit.log').read_text(encoding='utf8'),cfg['targets'])
    require(len(a)==info['named_audits'] and {n:a[n] for n in cfg['targets']}==info['targets'],'target audit')
    rejected=['sorry','wrong type','additional axiom']
    if key=='R04':
        rejected.append('problem80 sign change')
        require(info['entries']==128 and info['declarations']==127 and info['theorems']==103,'R04 counts')
        require('3,129,516 defined on both sides, 0 disagreements' in
                (folder/'finite.log').read_text(encoding='utf8'),'R04 finite check')
    require(info['negative']==rejected,'missing negative control')
    for name in ['build.py','verify_stage.py','Replay'+cfg['version'].split('.')[1]+'.lean']+(
            ['Claim04.lean','R04-recovered.json'] if key=='R04' else []):
        require(info['verifier'][name]==digest((ROOT/name).read_bytes()),'verifier drift: '+name)
    return info

def verify_distribution():
    path=ROOT/'SHA256SUMS'
    for line in path.read_text(encoding='utf8').splitlines():
        h,name=line.split('  ',1)
        f=ROOT/name
        require(f.resolve().is_relative_to(ROOT) and digest(f.read_bytes())==h,'distribution drift: '+name)
    print('PASS distribution',digest(path.read_bytes()))

def resolve_tool(executable,version):
    # Resolve elan once, so child checks outside the source dir use the same compiler.
    cmd=shutil.which(executable)
    require(cmd,'missing Lean '+version)
    with tempfile.TemporaryDirectory() as td:
        (Path(td)/'lean-toolchain').write_text('leanprover/lean4:v'+version+'\n',encoding='ascii')
        env={k:v for k,v in os.environ.items() if not k.startswith(('LEAN_','ELAN_TOOLCHAIN'))}
        prefix=subprocess.check_output([os.path.abspath(cmd),'--print-prefix'],env=env,
                                      cwd=td,encoding='utf8',timeout=1200).strip()
    real=Path(prefix)/'bin'/('lean.exe' if os.name=='nt' else 'lean')
    require(real.is_absolute() and real.is_file(),'missing selected Lean binary')
    return str(real)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('projects',nargs='*',help='e.g. R04 R12; default is every locked project')
    parser.add_argument('--lean19',default=os.getenv('LEAN19','lean'))
    parser.add_argument('--lean36',default=os.getenv('LEAN36','lean'))
    parser.add_argument('--packages',default=os.getenv('MATHLIB_PACKAGES'),
                        help='path to the directory containing the nine pinned repositories')
    parser.add_argument('--out',type=Path,help='a NEW directory for logs and receipts')
    parser.add_argument('--check',action='store_true',help='check shipped receipts only, without running Lean')
    parser.add_argument('--reports',type=Path,default=ROOT/'receipts',help='receipt root for --check')
    args=parser.parse_args()
    keys=args.projects or list(PROJECTS)
    require(len(keys)==len(set(keys)) and set(keys)<=PROJECTS.keys(),'unknown or repeated id')
    verify_distribution()
    if args.check:
        for key in keys:
            info=inspect_report(key,args.reports/key)
            print('PASS archived receipt',key,info['commit'][:12],info['declarations'])
        print('OFFLINE CHECK ONLY. No new Lean verification.')
        return 0
    dst=(args.out or ROOT/'runs'/uuid4().hex).resolve()
    dst.mkdir(parents=True,exist_ok=False)
    print('Output:',dst,flush=True)
    state={'status':'RUNNING','start':stamp(),'projects':keys,'results':{}}
    save(dst/'summary.json',state)
    for key in keys:
        folder=dst/key
        folder.mkdir()
        try:
            cfg=preflight(key)
            lean=resolve_tool(args.lean19 if cfg['version']=='4.19.0' else args.lean36,cfg['version'])
            with tempfile.TemporaryDirectory(prefix='ai4lean-') as t:
                stage=Path(t)/key
                try:
                    build(key,stage,lean,args.packages)
                    finish(key,stage,lean,args.packages,folder)
                    info=inspect_report(key,folder)
                except Exception:
                    for log in stage.glob('*.log'):
                        shutil.copyfile(log,folder/log.name)
                    raise
            state['results'][key]={'status':'PASS','sha256':digest((folder/'result.json').read_bytes())}
        except Exception as error:
            state['results'][key]={'status':'FAIL','reason':str(error)}
            save(folder/'failure.json',state['results'][key])
            print('FAIL',key,str(error),file=sys.stderr,flush=True)
        save(dst/'summary.json',state)
    ok=all(state['results'][k]['status']=='PASS' for k in keys)
    state.update(status='PASS' if ok else 'FAIL',end=stamp())
    save(dst/'summary.json',state)
    print(state['status'],len(keys),'project(s)')
    return 0 if ok else 1

if __name__=='__main__':
    try:
        sys.exit(main())
    except Exception as error:
        sys.exit('FAIL: '+str(error))
