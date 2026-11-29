"""Fail CI if generated artifacts or retired root notes become tracked again."""
from pathlib import PurePosixPath, Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
ROOT_FILES={'.gitattributes','.gitignore','README.md','pyproject.toml','setup.cfg','MANIFEST.in',
    'LICENSE','LICENSE.md','LICENSE.txt','NOTICE','CHANGELOG.md','CONTRIBUTING.md','SECURITY.md'}
DIRECTORIES={'.github','src','tests','examples','tools','docs','verification','benchmarks'}


def main():
    files=subprocess.check_output(['git','ls-files','-z'],cwd=ROOT).decode().split('\0')
    invalid=[]
    for name in filter(None,files):
        parts=PurePosixPath(name).parts
        if ((len(parts)==1 and name not in ROOT_FILES)
            or (len(parts)>1 and parts[0] not in DIRECTORIES)
            or any(p=='__pycache__' or p.endswith('.egg-info') or p.startswith('.env') for p in parts)
            or name.endswith(('.pyc','.pyo','.whl','.zip','.tar.gz','.mp4','.wav'))):
            invalid.append(name)
    if invalid: raise SystemExit('Unexpected tracked files:\n'+'\n'.join(invalid))
    print(f'Repository hygiene: PASS ({sum(bool(f) for f in files)} tracked files)')


if __name__=='__main__': main()
