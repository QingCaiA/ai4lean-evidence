"""Common release gates for clean builds. No prebuilt project imports are trusted."""
import json
import re
import shutil
from pathlib import Path
from build import ROOT, LOCK, PROJECTS, FLAGS, digest, order, require, run, save, setup, stamp

ALLOWED={'propext','Classical.choice','Quot.sound'}

def read(path):
    return json.loads(path.read_bytes())

def sources(src,cfg):
    for rel,want in cfg['files'].items():
        require(digest((src/rel).read_bytes())==want,'source changed: '+rel)
    require({p.relative_to(src).as_posix() for p in src.rglob('*.lean')} ==
            {n for n in cfg['files'] if n.endswith('.lean')},'extra Lean source')

def audit(text,targets):
    found={}
    for name,ax in re.findall(r"'([^'\n]+)' (?:depends on axioms: \[([^\]]*)\]|does not depend on any axioms)",text):
        used={s.strip() for s in ax.split(',') if s.strip()}
        require(used<=ALLOWED,'axiom at '+name)
        found[name]=sorted(used)
    require(set(targets)<=found.keys(),'missing audited names: '+str(set(targets)-found.keys()))
    return found

def replay_cmd(lean,adapter,names):
    return [lean,*FLAGS,'--run',adapter,*names]

def negative(lean,env,adapter,src,log):
    # A valid proof of another target must not satisfy a requested statement.
    # Only disposable test modules are altered.
    def compile_test(name,body,error=None):
        (src/(name+'.lean')).write_text(body,encoding='utf8')
        run([lean,*FLAGS,'-o',name+'.olean',name+'.lean'],src,env,log,error)
    compile_test('Hole','theorem testHole : True := by sorry\n','sorry')
    compile_test('Mismatch','theorem other : True := True.intro\nexample : False := other\n','type mismatch')
    compile_test('Injected','axiom extraPremise : False\ntheorem fake : False := extraPremise\n')
    run(replay_cmd(lean,adapter,['Injected']),src,env,log,'axiom: extraPremise')
    return ['sorry','wrong type','additional axiom']

def finish(key,stage,exe,packages,result):
    cfg=PROJECTS[key]
    src=stage/'source'
    info=read(stage/'build.json')
    sources(src,cfg)
    lean,env,runtime=setup(key,cfg,src,exe,packages)
    require(all(info[k]==v for k,v in runtime.items()),'environment drift')
    require(digest(LOCK.read_bytes())==info['lock'] and
            digest((ROOT/'build.py').read_bytes())==info['builder'],'build inputs changed')
    expected={'.'.join(p.relative_to(src).with_suffix('').parts) for p in order(src)}-set(cfg['exclude'])
    require(set(info['modules'])==expected and expected,'module drift')
    for mod,h in info['objects'].items():
        require(digest((src/(mod.replace('.','/')+'.olean')).read_bytes())==h,'object drift '+mod)
    require({p.relative_to(src).as_posix() for p in src.rglob('*.olean')} ==
            {m.replace('.','/')+'.olean' for m in info['objects']},'unexpected module object')
    for name in ['compile.log','audit.log','build.json','finite.log']:
        if (stage/name).exists():
            shutil.copyfile(stage/name,result/name)
    adapter=ROOT/('Replay'+cfg['version'].split('.')[1]+'.lean')
    audit_text=(stage/'audit.log').read_text(encoding='utf8')
    found=audit(audit_text,cfg['targets'])
    require(adapter.is_file(),'adapter missing')
    control_dir=stage/'checks'
    control_dir.mkdir(exist_ok=True)
    report=run(replay_cmd(lean,adapter,info['modules']),src,env,result/'kernel.log')
    obj=json.loads(report)
    save(result/'kernel.json',obj)
    require(obj['modules']==len(expected),'replay coverage')
    require(obj['declarations']==len(set(obj['names'])) and obj['theorems']>0,'declaration count')
    require(set(cfg['targets'])<=set(obj['names']),'target not in kernel replay')
    require(set(obj['axioms'])<=ALLOWED,'unapproved axiom')
    if cfg.get('expected_declarations'):
        actual=obj.get('entries',obj['declarations']) if key=='R04' else obj['declarations']
        require(actual==cfg['expected_declarations'],f'archived count mismatch: {actual}')
    if key=='R04':
        prior=read(ROOT/'R04-recovered.json')
        require(prior['commit']==cfg['commit'] and prior['audit_source_sha256']==cfg['files']['Audit.lean']
                and prior['locked_dependencies']==info['pins'],'R04 history mismatch')
        require('Checked 128 declarations in 13 modules.' in audit_text,'historical audit')
        finite=(result/'finite.log').read_text(encoding='utf8')
        require('468 numerators x 19,683 denominators = 9,211,644 pairs' in finite and
                '3,129,516 defined on both sides, 0 disagreements' in finite and
                len(re.findall(r'^(?:Euclidean|Minkowski)\s',finite,re.M))==12,'finite checks')
        # Import from this build but write no new proof into the subject modules.
        shutil.copyfile(ROOT/'Claim04.lean',control_dir/'Claim04.lean')
        run([lean,*FLAGS,'Claim04.lean'],control_dir,env,result/'claims.log')
        altered=(ROOT/'Claim04.lean').read_text(encoding='utf8').replace('δ = -(γ ^ 2) := problem80','δ = γ ^ 2 := problem80')
        (control_dir/'Wrong04.lean').write_text(altered,encoding='utf8')
        run([lean,*FLAGS,'Wrong04.lean'],control_dir,env,result/'negative.log','type mismatch')
    clean_env=dict(env,LEAN_PATH=str(control_dir))
    rejected=negative(lean,clean_env,adapter,control_dir,result/'negative.log')
    if key=='R04':
        rejected.append('problem80 sign change')
    sources(src,cfg)
    evidence={f.name:digest(f.read_bytes()) for f in result.iterdir() if f.is_file() and f.name!='result.json'}
    record=dict(project=key,status='PASS',commit=cfg['commit'],doi=cfg['doi'],started=info['start'],
                finished=stamp(),version=info['version'],modules=obj['modules'],theorems=obj['theorems'],
                declarations=obj['declarations'],entries=obj.get('entries',obj['declarations']),
                skipped=len(obj['skipped']),axioms=obj['axioms'],negative=rejected,
                named_audits=len(found),targets={n:found[n] for n in cfg['targets']},receipts=evidence,
                archive=info['archive_sha256'],lock=info['lock'],dependencies=info['pins'],
                verifier={p.name:digest(p.read_bytes()) for p in ROOT.iterdir()
                          if p.suffix in {'.lean','.py','.json'}},prior=cfg['previous'])
    save(result/'result.json',record)
    print('PASS',key,record['modules'],'modules',record['declarations'],'declarations',
          record['theorems'],'theorem declarations',record['named_audits'],'named audits',flush=True)
    return record
