"""Release gate: docs/evidence in sdist, exact source wheel, no private files."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import sys
import tarfile
from zipfile import ZipFile
from email.parser import BytesParser
import re
from check_repository import revision_name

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
            'verification/tests.txt','verification/baseline.txt','verification/report.json',
            'verification/benchmark.json','verification/speech_vi.json',
            'verification/speech_vi.mp3',
            'examples/classroom.py','examples/integrated.py','tests/test_integration.py',
            'tools/acceptance.py','tools/benchmark.py','tools/preview_browser_smoke.py'}
        if not required<=paths: raise ValueError(f'Missing source files: {sorted(required-paths)}')
        for name in ('report.json','tests.txt','baseline.txt','benchmark.json'):
            member=archive.extractfile(prefix+'verification/'+name)
            if member is None or member.read()!=(ROOT/'verification'/name).read_bytes():
                raise ValueError(f'Stale source-distribution evidence: {name}')
        names+=list(paths)
    forbidden={'.git','.venv-accept','.venv-v04','projects','template','audio','output','build','dist'}
    for name in names:
        parts=PurePosixPath(name).parts
        if any(revision_name(p) for p in parts): raise ValueError(f'Noncanonical archive member: {name}')
        if any(p in forbidden or p.startswith('.env') or p=='__pycache__' or p.endswith(('.pyc','.pyo')) for p in parts):
            raise ValueError(f'Private/generated archive member: {name}')
    report_path=ROOT/'verification/report.json'
    for name in ('report.json','tests.txt','baseline.txt','benchmark.json'):
        if b'\r\n' in (report_path.parent/name).read_bytes():
            raise ValueError(f'Verification must use LF bytes: {name}')
    report=json.loads(report_path.read_text(encoding='utf-8'))
    if report['version']!=metadata['Version']: raise ValueError('Package and verification version mismatch')
    for name,digest in report['evidence_sha256'].items():
        if hashlib.sha256((report_path.parent/name).read_bytes()).hexdigest()!=digest:
            raise ValueError(f'Evidence checksum mismatch: {name}')
    for name,digest in report['test_sources_sha256'].items():
        content=(ROOT/'tests'/name).read_bytes().replace(b'\r\n',b'\n')
        if hashlib.sha256(content).hexdigest()!=digest: raise ValueError(f'Test source changed since verification: {name}')
    print('Distribution/source/evidence checks: PASS')


if __name__=='__main__': check(Path(sys.argv[1]))
