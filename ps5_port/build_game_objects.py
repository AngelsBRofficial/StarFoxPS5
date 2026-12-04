#!/usr/bin/env python3
"""Compile locally owned, already prepared game modules into PS5 ELF objects.
Does not extract, decrypt, link the game runtime, or install anything.
"""
import argparse
import os
from pathlib import Path
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
# Expected text size, ro offset, data offset from the supplied v131072 manifest.
EXPECTED = {
    'main': (0xbff3380, 0xbff4000, 0xccc6000),
    'subsdk0': (0x64620, 0x65000, 0xb1000),
    'subsdk1': (0x260bd0, 0x261000, 0x1411000),
    'subsdk2': (0xf1000, 0xf1000, 0x95a000),
    'subsdk3': (0x4a00, 0x5000, 0xa000),
    'sdk': (0x87c4b0, 0x87d000, 0xe3b000),
}
ORDER = ['subsdk3', 'subsdk0', 'subsdk1', 'subsdk2', 'sdk', 'main']


def check_module(game, name):
    nso = game / 'extracted/patch_v131072/exefs' / name
    img = game / 'work' / (name + '.bin')
    with nso.open('rb') as f:
        h = f.read(0x100)
    if len(h) < 0x100 or h[:4] != b'NSO0':
        raise ValueError(f'{name}: invalid NSO header')
    segs = [struct.unpack_from('<IIII', h, 0x10 + i * 0x10) for i in range(3)]
    actual = (segs[0][2], segs[1][1], segs[2][1])
    if actual != EXPECTED[name]:
        raise ValueError(f'{name}: segment layout mismatch {actual!r}, expected {EXPECTED[name]!r}')
    minimum = max(s[1] + s[2] for s in segs)
    if img.stat().st_size < minimum:
        raise ValueError(f'{name}: truncated image')
    with img.open('rb') as f:
        f.seek(4)
        off = struct.unpack('<I', f.read(4))[0]
        f.seek(off)
        if f.read(4) != b'MOD0':
            raise ValueError(f'{name}: MOD0 not found')
    print(f'OK {name}: layout matches manifest; image={img.stat().st_size} bytes', flush=True)


def verify_elf(path):
    with path.open('rb') as f:
        h = f.read(64)
    if len(h) != 64 or h[:6] != b'\x7fELF\x02\x01' or struct.unpack_from('<HH', h, 16) != (1, 62):
        raise ValueError(f'Not an ELF64 x86-64 relocatable object: {path}')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--game', required=True, type=Path)
    ap.add_argument('--sdk', required=True, type=Path)
    ap.add_argument('--module', choices=ORDER + ['all'], default='subsdk3')
    ap.add_argument('--jobs', type=int, default=4)
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--keep-src', action='store_true')
    a = ap.parse_args()
    if not sys.platform.startswith('linux') or not 1 <= a.jobs <= 32:
        raise ValueError('Use Linux/WSL with 1-32 jobs')
    game, sdk = a.game.resolve(), a.sdk.resolve()
    if ROOT == game or ROOT.is_relative_to(game) or game.is_relative_to(ROOT):
        raise ValueError('Keep builder and original game in separate directories')
    print('STARFOX PS5 RECOMP — ANGELSBR V0.0.5A: GAME OBJECTS', flush=True)
    for n in ORDER:
        check_module(game, n)
    for p in ('kit/kit.json', 'tools/bin/clang', 'kit/sdk/target/include/c++/v1'):
        if not (sdk / p).exists():
            raise FileNotFoundError(sdk / p)
    subprocess.run([str(sdk/'tools/bin/clang'), '--version'], check=True)
    import capstone, lz4.block
    print('Dependencies OK; capstone', capstone.__version__, flush=True)
    if a.check:
        print('PASS PREFLIGHT (layout only; not full integrity verification)', flush=True)
        return
    os.environ['STARFOX_PS5_KIT'] = str(sdk)
    os.environ['STARFOX_INPUT_ROOT'] = str(game)
    sys.path.insert(0, str(ROOT/'recomp'))
    import fullbuild
    names = ORDER if a.module == 'all' else [a.module]
    for n in names:
        fullbuild.build_module(n, a.jobs, '2', a.keep_src, 60000)
        objdir = ROOT/'recomp/build/full'/n
        objs = [Path(x) for x in (objdir/'objs.txt').read_text().splitlines() if x.strip()]
        if not objs:
            raise RuntimeError('No objects generated')
        for p in objs:
            verify_elf(p)
        print(f'PASS {n}: {len(objs)} ELF64 x86-64 objects', flush=True)
    print('PASS GAME OBJECT STAGE — NOT LINKED / NOT PLAYABLE', flush=True)


if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        print(f'ERROR: {e}', file=sys.stderr, flush=True)
        raise
