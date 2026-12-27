"""Print the release manifest. Review any change before replacing SHA256SUMS."""
from pathlib import Path
import hashlib
root=Path(__file__).resolve().parent
def lines():
    for f in sorted(root.rglob('*'),key=lambda p:p.relative_to(root).as_posix()):
        rel=f.relative_to(root)
        if set(rel.parts)&{'.git','.lake','runs','__pycache__','deps'} or not f.is_file():
            continue
        if rel.as_posix()=='SHA256SUMS' or f.suffix in ('.pyc','.olean','.ilean'):
            continue
        if f.is_symlink() or not f.resolve().is_relative_to(root):
            raise ValueError('symlink or external path: '+str(rel))
        yield hashlib.sha256(f.read_bytes()).hexdigest()+'  '+rel.as_posix()

if __name__=='__main__':
    import sys
    sys.stdout.buffer.write(('\n'.join(lines())+'\n').encode('utf8'))
