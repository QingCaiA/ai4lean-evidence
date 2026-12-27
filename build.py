"""Source-locked Lean project builder. Only use trusted project code and toolchains."""
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from graphlib import TopologicalSorter
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent
LOCK = ROOT / 'projects.json'
PROJECTS = json.loads(LOCK.read_bytes())
LEAN = {'4.19.0': '6caaee842e94', '4.36.0': '611c117bfaf7'}

def require(ok, why):
    if not ok:
        raise ValueError(why)

def digest(b):
    return hashlib.sha256(b).hexdigest()

def stamp():
    return datetime.now(timezone.utc).isoformat()

def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True)+'\n',encoding='utf8')

def extract(key, cfg, src):
    b=(ROOT/'inputs'/(key+'.zip')).read_bytes()
    require(digest(b)==cfg['archive_sha256'],'archive hash mismatch')
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        seen=set()
        for name in z.namelist():
            if name.endswith('/'):
                continue
            require(name.startswith(cfg['prefix']), 'wrong archive prefix')
            rel=name[len(cfg['prefix']):]
            require(rel in cfg['files'] and rel.casefold() not in seen,'unexpected or repeated file '+rel)
            require(not any(p in ('','.','..') for p in rel.split('/')) and not re.search(r'[:\\]',rel)
                    and PurePosixPath(rel).suffix not in ('.olean','.ilean','.dll','.so','.dylib'), 'invalid path')
            seen.add(rel.casefold())
            data=z.read(name)
            require(digest(data)==cfg['files'][rel],'member mismatch '+rel)
            f=src/rel
            f.parent.mkdir(parents=True,exist_ok=True)
            f.write_bytes(data)
        require(len(seen)==len(cfg['files']), 'missing file')
    require((src/'lean-toolchain').read_text().strip()=='leanprover/lean4:v'+cfg['version'],'toolchain lock')

def order(src):
    # Pilot inputs use ordinary single-module imports. Reject unsupported syntax.
    modules={'.'.join(p.relative_to(src).with_suffix('').parts):p for p in src.rglob('*.lean')
             if p.name!='lakefile.lean'}
    graph={}
    for m,p in modules.items():
        refs=[]
        for l in p.read_text(encoding='utf-8-sig').splitlines():
            match=re.match(r'^\s*(?:(?:public|meta)\s+)?import\s+([^\s]+)',l)
            if match and match[1] in modules:
                refs.append(match[1])
        graph[m]=refs
    return [modules[m] for m in TopologicalSorter(dict(sorted(graph.items()))).static_order()]

def setup(key,cfg,src,exe,packages):
    lean=shutil.which(str(exe))
    require(lean, 'missing lean executable: '+str(exe))
    lean=os.path.abspath(lean)
    env={k:v for k,v in os.environ.items() if not k.startswith(('LEAN_','ELAN_TOOLCHAIN'))}
    env['PATH']=str(Path(lean).parent)+os.pathsep+env.get('PATH','')
    def capture(argv,cwd):
        r=subprocess.run(argv,cwd=cwd,env=env,capture_output=True,encoding='utf8',errors='replace',timeout=180)
        require(r.returncode==0, r.stderr[-500:] or str(argv))
        return r.stdout.strip()
    ver=capture([lean,'--version'],src)
    require('version '+cfg['version']+',' in ver and LEAN[cfg['version']] in ver, 'wrong Lean: '+ver)
    prefix=Path(capture([lean,'--print-prefix'],src))
    require((prefix/'lib/lean/Std.olean').is_file(),'invalid Lean prefix')
    env['LEAN_SYSROOT']=str(prefix)
    paths=[str(src)]
    manifest=src/'lake-manifest.json'
    deps=json.loads(manifest.read_bytes())['packages'] if manifest.exists() else []
    require(bool(deps)==cfg['mathlib'],'dependency profile')
    pins={}
    for dep in deps:
        name=dep['name']
        require(packages and re.fullmatch(r'[A-Za-z0-9_-]+',name),'need --packages for '+key)
        p=Path(packages).resolve()/name
        h=capture(['git','--no-optional-locks','rev-parse','HEAD'],p)
        require(h==dep['rev'], 'dependency revision mismatch: '+name)
        require(not capture(['git','--no-optional-locks','status','--porcelain','--untracked-files=no'],p),
                'tracked files modified in '+name)
        lib=p/'.lake/build/lib/lean'
        if lib.is_dir():
            paths.append(str(lib))
        pins[name]=h
    env['LEAN_PATH']=os.pathsep.join(paths)
    return lean,env,dict(version=ver,lean_sha256=digest(Path(lean).read_bytes()),pins=pins)

def run(args,src,env,log,negative=None):
    cmd=list(map(str,args))
    with log.open('a',encoding='utf8') as out:
        out.write('$ '+Path(cmd[0]).name+' '+' '.join(cmd[1:])+'\n')
        out.flush()
        r=subprocess.run(cmd,cwd=src,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                         encoding='utf8',errors='replace',timeout=1200)
        out.write(r.stdout+'\nexit '+str(r.returncode)+'\n')
    if negative is None:
        require(r.returncode==0, str(log.name)+' failed: '+r.stdout[-1000:])
    else:
        require(r.returncode>0 and negative.lower() in r.stdout.lower(),'unexpected negative control output: '+r.stdout[-420:])
    return r.stdout

FLAGS=['-j2','-s65536','-DwarningAsError=true']

def build(key,dest,exe,packages):
    cfg=PROJECTS[key]
    dest.mkdir(parents=True,exist_ok=False)
    src=dest/'source'
    src.mkdir()
    start=stamp()
    extract(key,cfg,src)
    lean,env,info=setup(key,cfg,src,exe,packages)
    info.update(start=start,project=key,lock=digest(LOCK.read_bytes()),builder=digest(Path(__file__).read_bytes()),
                modules=[],objects={},archive_sha256=cfg['archive_sha256'])
    require(not list(src.rglob('*.olean')),'precompiled object')
    for f in order(src):
        path=f.relative_to(src)
        m='.'.join(path.with_suffix('').parts)
        if m in cfg['exclude'] and m!='Audit':
            continue
        print(key,m,flush=True)
        target=path.with_suffix('.olean')
        text=run([lean,*FLAGS,'-o',target.as_posix(),path.as_posix()],src,env,dest/'compile.log')
        info['objects'][m]=digest((src/target).read_bytes())
        if m not in cfg['exclude']:
            info['modules'].append(m)
        if '#print axioms' in f.read_text(encoding='utf8') or m=='Audit':
            with (dest/'audit.log').open('a',encoding='utf8') as out:
                out.write(text+'\n')
    for cmd in cfg['finite']:
        run([sys.executable,'-B','-X','utf8',*cmd.split()],src,env,dest/'finite.log')
    info['built']=stamp()
    save(dest/'build.json',info)
    return info
