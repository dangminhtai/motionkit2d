"""Package library sources, docs, tests and examples; exclude local projects/data."""
from pathlib import Path
import re
from zipfile import ZipFile, ZIP_DEFLATED
from check_repository import revision_name

ROOT=Path(__file__).resolve().parents[1]


def main():
    version=re.search(r'^version = "([^"]+)"', (ROOT/'pyproject.toml').read_text(encoding='utf-8'),re.MULTILINE)[1]
    destination=ROOT/'dist'/f'MotionKit2D-v{version}.zip'
    destination.parent.mkdir(exist_ok=True)
    files=[ROOT/name for name in ('README.md','pyproject.toml','setup.cfg','MANIFEST.in','.gitignore','.gitattributes')]
    for folder in ('src/motionkit2d','tests','examples','tools','docs','verification'):
        for path in (ROOT/folder).rglob('*'):
            if path.is_file() and '__pycache__' not in path.parts and path.suffix in {'.py','.json','.ps1','.ttf','.txt','.md'} and path.name!='release_milestone.py' and not any(revision_name(p) for p in path.relative_to(ROOT).parts):
                files.append(path)
    with ZipFile(destination,'w',ZIP_DEFLATED) as archive:
        for path in sorted(set(files)):
            archive.write(path,'MotionKit2D/'+path.relative_to(ROOT).as_posix())
    with ZipFile(destination) as archive:
        names=set(archive.namelist())
        required={'MotionKit2D/tests/test_director.py','MotionKit2D/examples/episode.json',
            'MotionKit2D/src/motionkit2d/characters/expressions.py'}
        if not required<=names: raise RuntimeError('Missing required release sources')
        if archive.testzip() is not None: raise RuntimeError('ZIP CRC verification failed')
    print(destination)


if __name__=='__main__': main()
