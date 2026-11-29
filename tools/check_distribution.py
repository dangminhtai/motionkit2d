"""Release gate: docs/evidence in sdist, exact source wheel, no private files."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import sys
import tarfile
from zipfile import ZipFile
from email.parser import BytesParser
import re

ROOT=Path(__file__).resolve().parents[1]


def check(folder):
    wheels=list(folder.glob('*.whl')); sdists=list(folder.glob('*.tar.gz'))
    if len(wheels)!=1 or len(sdists)!=1: raise ValueError('Expected exactly one wheel and one sdist')
    with ZipFile(wheels[0]) as archive:
        names=archive.namelist()
        metadata=BytesParser().parsebytes(archive.read(next(n for n in names if n.endswith('.dist-info/METADATA'))))
        urls=metadata.get_all('Project-URL',[])
        for label in ('Repository','Documentation','Verification'):
            if not any(url.startswith(label+', https://github.com/dangminhtai/motionkit2d') for url in urls):
                raise ValueError(f'Missing public {label} metadata')
        for link in re.findall(r'\]\(([^)]+)\)',metadata.get_payload()):
            if not link.startswith(('https://','http://','#')): raise ValueError(f'Relative link in PyPI description: {link}')
        for source in (ROOT/'src/motionkit2d').rglob('*.py'):
            if archive.read('motionkit2d/'+source.relative_to(ROOT/'src/motionkit2d').as_posix())!=source.read_bytes():
                raise ValueError(f'Stale wheel source: {source.name}')
    with tarfile.open(sdists[0]) as archive:
        members=archive.getmembers(); prefix=members[0].name.split('/')[0]+'/'
        paths={m.name.removeprefix(prefix) for m in members}
        required={'docs/index.md','docs/guide.md','docs/verification.md',
            'verification/v1.0.0/tests-installed.txt','verification/v1.0.0/acceptance.json',
            'examples/classroom.py','tests/test_roadmap.py','tools/acceptance_v1.py'}
        if not required<=paths: raise ValueError(f'Missing source files: {sorted(required-paths)}')
        names+=list(paths)
    forbidden={'.git','.venv-accept','.venv-v04','projects','template','audio','output','build','dist'}
    for name in names:
        parts=PurePosixPath(name).parts
        if any(p in forbidden or p.startswith('.env') or p=='__pycache__' or p.endswith(('.pyc','.pyo')) for p in parts):
            raise ValueError(f'Private/generated archive member: {name}')
    manifest_path=ROOT/'verification/v1.0.0/manifest.json'
    manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
    for name,digest in manifest['files_sha256'].items():
        if hashlib.sha256((manifest_path.parent/name).read_bytes()).hexdigest()!=digest:
            raise ValueError(f'Historical evidence changed: {name}')
    print('Distribution/source/evidence checks: PASS')


if __name__=='__main__': check(Path(sys.argv[1]))
