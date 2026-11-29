"""Maintainer helper: bump version, run regression, commit explicit paths."""
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]


def main():
    version,message,*extra=sys.argv[1:]
    for filename,pattern,replacement in (
        ('pyproject.toml',r'version = "[^"]+"',f'version = "{version}"'),
        ('src/motionkit2d/__init__.py',r"__version__ = '[^']+'",f"__version__ = '{version}'")):
        path=ROOT/filename
        before=path.read_text(encoding='utf-8')
        after=re.sub(pattern,replacement,before,count=1)
        if after!=before: path.write_text(after,encoding='utf-8')
    env={**os.environ,'PYTHONPATH':str(ROOT/'src')}
    result=subprocess.run([sys.executable,'-m','unittest','discover','-s','tests','-v'],cwd=ROOT,env=env,capture_output=True,text=True)
    out=ROOT/'output'; out.mkdir(exist_ok=True)
    log=out/f'tests_{version}.txt'; log.write_text(result.stdout+result.stderr,encoding='utf-8')
    print((result.stdout+result.stderr)[-1000:])
    if result.returncode: raise SystemExit(result.returncode)
    plan=ROOT/'roadmap_v1.md'
    with plan.open('a',encoding='utf-8') as file: file.write(f'\n- {version}: regression PASS; `{log.relative_to(ROOT).as_posix()}`.\n')
    paths=['src/motionkit2d','tests/test_roadmap.py','pyproject.toml','roadmap_v1.md','tools/release_milestone.py',*extra]
    subprocess.run(['git','add','--',*paths],cwd=ROOT,check=True)
    subprocess.run(['git','commit','-m',message],cwd=ROOT,check=True)


if __name__=='__main__': main()
