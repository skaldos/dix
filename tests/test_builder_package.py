from __future__ import annotations

import json
import os
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

from dix.modules import first_party_module_path

REPOSITORY = Path(__file__).resolve().parents[1]
FIXTURE = Path('tests/fixtures/builder/delivery.py')
FILES = ['README.md', 'compositions/create/composition.toml', 'compositions/create/runtime.py',
         'compositions/loom/composition.toml', 'compositions/loom/runtime.py']


def execute(python, script, mode, cwd, *, source=None):
    env = {k: v for k, v in os.environ.items() if k not in ('PYTHONPATH', 'PYTHONHOME')}
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    if source is not None:
        env['PYTHONPATH'] = str(source / 'src')
    result = subprocess.run([str(python), *(['-I', '-B'] if mode == 'wheel' else []), str(script), mode],
                            cwd=cwd, env=env, capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stderr
    proof = json.loads(result.stdout)
    assert proof['mode'] == mode and all(value for key, value in proof.items() if key != 'mode')
    return proof


def test_first_party_source_resolves_and_executes_both_surfaces(tmp_path):
    assert first_party_module_path('dix/builder') == REPOSITORY / 'modules/dix/builder'
    execute(sys.executable, REPOSITORY / FIXTURE, 'source', tmp_path, source=REPOSITORY)


def test_sdist_and_isolated_wheel_contain_and_execute_real_builder_graphs(tmp_path):
    dist = tmp_path / 'dist'
    result = subprocess.run(['uv', 'build', '--sdist', '--wheel', '--no-sources', '--out-dir', str(dist)],
                            cwd=REPOSITORY, capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stderr
    wheel, = dist.glob('*.whl')
    sdist, = dist.glob('*.tar.gz')
    with zipfile.ZipFile(wheel) as archive:
        for relative in FILES:
            assert archive.read('dix/_modules/dix/builder/' + relative) == (
                REPOSITORY / 'modules/dix/builder' / relative).read_bytes()
    unpack = tmp_path / 'sdist'; unpack.mkdir()
    with tarfile.open(sdist) as archive:
        prefix, = {name.split('/')[0] for name in archive.getnames()}
        for relative in FILES:
            assert archive.extractfile(prefix + '/modules/dix/builder/' + relative).read() == (
                REPOSITORY / 'modules/dix/builder' / relative).read_bytes()
        archive.extractall(unpack, filter='data')
    source = unpack / prefix
    venv = tmp_path / 'isolated'
    result = subprocess.run(['uv', 'venv', '--python', sys.executable, str(venv)],
                            capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stderr
    python = venv / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    result = subprocess.run(['uv', 'pip', 'install', '--python', str(python), '--no-deps', str(wheel)],
                            capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stderr
    # sdist must execute its own source, not the original checkout or installed wheel.
    execute(python, source / FIXTURE, 'sdist', tmp_path, source=source)
    # Isolated mode ignores source PYTHONPATH; native first-party resolution must use package data.
    execute(python, REPOSITORY / FIXTURE, 'wheel', tmp_path)
