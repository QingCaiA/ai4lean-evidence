"""Rebuild public Git-tree snapshots and replay their complete selected proof libraries."""
import argparse
import concurrent.futures as cf
from datetime import datetime,timezone
from graphlib import TopologicalSorter
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from build import FLAGS,setup,run,require,stamp,digest,save
from verify_stage import negative,ALLOWED
from prepare import prepare

PLAN=HERE/'plan.json'
SPEC=json.loads(PLAN.read_bytes())
def hashed(value):
    return digest(json.dumps(value,sort_keys=True,ensure_ascii=True).encode())

def module(name):
    require(re.fullmatch(r'[\w/]+\.lean',name) and not name.startswith('/') and '//' not in name,name)
    return name[:-5].replace('/','.')

def check_module_set(config,compiled):
    wanted={module(n) for n in config['modules']}
    require(wanted==set(compiled) and len(compiled)==len(wanted),'module coverage mismatch')

def check_report(cfg,r):
    check_module_set(cfg,r['module_names'])
    require(len(r['module_names'])==r['modules'],'count mismatch')
    require(r['theorems']>0 and len(set(r['names']))==r['declarations'],'invalid declaration count')
    require(set(r['axioms'])<=ALLOWED,'axiom outside allowlist')
    missing=set(cfg['targets'])-set(r['names'])
    require(not missing,'missing named targets: '+str(sorted(missing)[:12]))
    if cfg['historical_counts']:
        actual=r.get('primary_counts',[r['modules'],r['declarations'],r['theorems']])
        require(cfg['historical_counts']==actual,'historical counts differ '+str(actual))

def load_commit(source,cache):
    repo,rev=source['repo'],source['commit']
    require(re.fullmatch('[A-Za-z0-9._-]+',repo) and re.fullmatch('[a-f0-9]{40}',rev),'bad source id')
    if rev not in cache:
        url=f'https://codeload.github.com/QingCaiA/{repo}/zip/{rev}'
        for attempt in range(3):
            try:
                with urllib.request.urlopen(url,timeout=75) as response:
                    data=response.read()
                arc=zipfile.ZipFile(io.BytesIO(data))
                require(arc.comment.decode()==rev,'unexpected commit')
                cache[rev]=arc
                break
            except Exception:
                if attempt==2:raise
                time.sleep(3*(1+attempt))
    return cache[rev]

def inputs(cfg,cache):
    result={}
    source=cfg['source']
    extra=source.get('extra',{})
    for file,h in cfg['modules'].items():
        origin=extra if file in extra.get('paths',[]) else source
        arc=load_commit(origin,cache)
        data=arc.read(origin['repo']+'-'+origin['commit']+'/'+origin['prefix']+file)
        require(digest(data)==h,'input hash mismatch '+file)
        result[module(file)]=data
    return result

def graph(files):
    imports={m:re.findall(r'(?m)^\s*import\s+(\S+)',b.decode('utf-8-sig')) for m,b in files.items()}
    return {m:sorted(set(refs)&files.keys()) for m,refs in imports.items()},sorted({v for refs in imports.values() for v in refs if v.startswith('Mathlib.')})

def compile_all(src,files,compiler,env,cache,output,jobs,identity):
    graph_data,_=graph(files)
    source_store={}
    schedule=TopologicalSorter(graph_data)
    schedule.prepare()
    log=output/'compilation.txt'
    objects={}
    for m,b in files.items():
        path=src/(m.replace('.','/')+'.lean')
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(b)
        source_store[m]=digest(b)
    def one(m):
        file=m.replace('.','/')
        obj=file+'.olean'
        key=hashed([identity,m,source_store[m],[(k,objects[k]['key']) for k in graph_data[m]]])
        original=cache.get(key)
        if original is None:
            run([compiler,*FLAGS,'-o',obj,file+'.lean'],src,env,log)
            h=digest((src/obj).read_bytes())
            cache[key]=(src/obj,h)
        else:
            shutil.copyfile(original[0],src/obj)
            h=digest((src/obj).read_bytes())
            require(h==original[1],'reuse digest mismatch')
        objects[m]=dict(key=key,sha256=h,source_sha256=source_store[m],reused=bool(original))
    with cf.ThreadPoolExecutor(jobs) as pool:
        pending={}
        while schedule.is_active():
            for m in schedule.get_ready():pending[pool.submit(one,m)]=m
            done=cf.wait(pending,return_when=cf.FIRST_COMPLETED).done
            for f in done:
                f.result()
                schedule.done(pending.pop(f))
    for m,h in source_store.items():
        require(digest((src/(m.replace('.','/')+'.lean')).read_bytes())==h,'source drift')
    require({p.relative_to(src).as_posix() for p in src.rglob('*.olean')}==
            {m.replace('.','/')+'.olean' for m in files},'unexpected object')
    save(output/'objects.json',objects)
    return objects

def verify(key,files,wd,output,cache,packages,exe,jobs):
    cfg=SPEC['projects'][key]
    start=stamp()
    src=wd/key
    src.mkdir()
    (src/'lean-toolchain').write_text('leanprover/lean4:v'+cfg['version']+'\n')
    pins=SPEC['pins'] if cfg['mathlib'] else {}
    save(src/'lake-manifest.json',dict(packages=[dict(name=k,rev=v) for k,v in pins.items()]))
    lean,env,info=setup(key,cfg,src,exe,packages)
    adapter=HERE/'Replay19.lean' if cfg['version']=='4.19.0' else HERE/'Replay36.lean'
    identity=hashed([info,FLAGS,digest(adapter.read_bytes())])
    objects=compile_all(src,files,lean,env,cache,output,jobs,identity)
    check_module_set(cfg,objects)
    def replay(names):
        ordered=list(TopologicalSorter(graph(files)[0]).static_order()) if key=='Lotto' else sorted(names)
        raw=run([lean,*FLAGS,'--run',adapter,*ordered],src,env,output/'replay.log')
        return json.loads(raw)
    result=replay(objects)
    if key=='Lotto':
        require(result['theorems']==347 and result['repeated_names']==['Lotto.bound.eq_1']
                and result['theorems']+result['identical_repeats']==348,'Lotto theorem count drift')
    if cfg['supplement']:
        primary=replay(set(objects)-{module(n) for n in cfg['supplement']})
        result['primary_counts']=[primary[k] for k in ('modules','declarations','theorems')]
    save(output/'kernel.json',result)
    check_report(cfg,result)
    try:
        check_report(dict(cfg,targets=cfg['targets']+['Missing.EvidenceTarget000']),result)
    except ValueError as e:
        require('missing named targets' in str(e),'wrong rejection')
    else:
        raise ValueError('missing target accepted')
    neg=wd/(key+'-negative')
    neg.mkdir()
    shutil.copyfile(src/'lean-toolchain',neg/'lean-toolchain')
    controls=negative(lean,dict(env,LEAN_PATH=str(neg)),adapter,neg,output/'negative.log')
    controls.append('missing named target')
    for m,obj in objects.items():
        require(digest((src/(m.replace('.','/')+'.olean')).read_bytes())==obj['sha256'],'post-replay object drift')
    fresh=sum(not x['reused'] for x in objects.values())
    row=dict(key=key,status='PASS',start=start,end=stamp(),commit=os.getenv('GITHUB_SHA','local'),
             framework=identity,config=hashed(cfg),lean=info,targets=len(cfg['targets']),
             source=cfg['source']['commit'],modules=len(objects),compiled=fresh,
             reused=len(objects)-fresh,declarations=result['declarations'],theorems=result['theorems'],
             axioms=result['axioms'],rejected=controls,
             evidence={f.name:digest(f.read_bytes()) for f in output.iterdir() if f.is_file()})
    save(output/'result.json',row)
    print('PASS',key,'modules',row['modules'],'fresh',fresh,'replayed',row['declarations'],'targets',row['targets'],flush=True)
    return row

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('group',choices=SPEC['groups'])
    ap.add_argument('--only',nargs='+')
    ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--lean',default='lean')
    ap.add_argument('--packages',type=Path)
    ap.add_argument('--jobs',type=int,default=2)
    a=ap.parse_args()
    group=SPEC['groups'][a.group]
    keys=a.only or group['projects']
    require(keys and set(keys)<=set(group['projects']) and len(keys)==len(set(keys)),'invalid selection')
    dest=a.out.resolve()
    dest.mkdir(parents=True,exist_ok=False)
    state=dict(group=a.group,status='RUNNING',projects=keys,plan=digest(PLAN.read_bytes()),
               run=os.getenv('GITHUB_RUN_ID','local'),results={})
    def update():save(dest/'summary.json',state)
    update()
    with tempfile.TemporaryDirectory(prefix='evidence-') as tmp:
        wd=Path(tmp)
        arcs={};data={};cache={};imports=set()
        for key in keys:
            (dest/key).mkdir()
            try:
                data[key]=inputs(SPEC['projects'][key],arcs)
                imports.update(graph(data[key])[1])
            except Exception as e:
                print('FAIL input',key,e,flush=True)
                state['results'][key]=dict(status='FAIL',error=str(e))
                update()
        packages=a.packages
        if not packages and any(SPEC['projects'][k]['mathlib'] for k in data):
            prepare(wd/'deps','lake',imports)
            packages=wd/'deps/.lake/packages'
        for key,files in data.items():
            print('START',key,stamp(),flush=True)
            try:
                row=verify(key,files,wd,dest/key,cache,packages,a.lean,a.jobs)
                state['results'][key]=dict(status='PASS',receipt=digest((dest/key/'result.json').read_bytes()))
            except Exception as e:
                print('FAIL',key,str(e)[-850:],flush=True)
                state['results'][key]=dict(status='FAIL',error=str(e))
            update()
    state['status']='PASS' if all(state['results'][k]['status']=='PASS' for k in keys) else 'FAIL'
    update()
    return int(state['status']!='PASS')
if __name__=='__main__':
    sys.exit(main())
