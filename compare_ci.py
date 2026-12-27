"""Compare Linux reports with the fixed Windows receipts, excluding host-specific data."""
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from run import inspect_report, ROOT, require, read
def compare(key,runner):
    a=ROOT/'receipts'/key
    b=runner/key
    x,y=inspect_report(key,a),inspect_report(key,b)
    for field in ('project','status','commit','doi','archive','lock','modules','entries',
                  'declarations','theorems','targets','named_audits','negative','dependencies','axioms'):
        require(x[field]==y[field],key+' mismatch: '+field)
    k,l=read(a/'kernel.json'),read(b/'kernel.json')
    for field in ('names','repeated_names','module_names','direct_external_imports','externalImports'):
        require(k.get(field)==l.get(field),key+' kernel mismatch: '+field)
    for field in ('modules','pins'):
        require(read(a/'build.json')[field]==read(b/'build.json')[field],key+' build mismatch: '+field)
    if key=='R04':
        def results(root):
            return [line for line in (root/'finite.log').read_text(encoding='utf8').splitlines()
                    if line.strip() and not line.startswith('$ ')]
        require(results(a)==results(b),'R04 finite field output mismatch')
    print('PASS cross-check',key,'all replayed names; excluded implementation records:',len(k['skipped']),len(l['skipped']))
if __name__=='__main__':
    path=Path(sys.argv[1])
    cases=sys.argv[2:]
    summary=read(path/'summary.json')
    require(cases and summary['projects']==cases and summary['status']=='PASS','batch scope')
    for key in cases:
        compare(key,path)
