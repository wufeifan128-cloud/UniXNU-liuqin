#!/usr/bin/env python3
"""Compile the liuqin link stubs (package/LinkStubs.cpp) into an archive.

The patched XNU calls native_* platform functions (display probe, RAM block,
verified boot, exit trace), but the liuqin device repository has no package/
yet, so nothing defines them and the kernel link fails. This script compiles
the minimal bring-up stubs in package/LinkStubs.cpp into
build/liuqin-link-stubs/libLiuqinLinkStubs.a, which the defconfig force-loads
via CONFIG_XNU_EXTRA_LD_ARCHIVES. The stubs only make the kernel LINK; they
are not real implementations (see LinkStubs.cpp).

Builds with the same compile record as build-arm-driver.py (the
IOPlatformExpert record from the bootstrap pass), so the object carries the
same arm64e architecture and deployment as the kernel.
"""
import json
import os
from pathlib import Path
import subprocess
import sys

from kernel_target import check_object

ROOT = Path(__file__).resolve().parents[1]
DEVICE = Path(os.environ.get('UNIXNU_DEVICE') or ROOT)


def find_stub():
    """Locate package/LinkStubs.cpp in the device repo or the build tree."""
    candidates = [
        DEVICE / 'package' / 'LinkStubs.cpp',
        ROOT / 'kits' / 'liuqin' / 'LinkStubs.cpp',
        ROOT / 'package' / 'LinkStubs.cpp',
        ROOT / 'scripts' / 'LinkStubs.cpp',
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise SystemExit('LinkStubs.cpp not found under the device package or build tree')


def main():
    source = find_stub()
    record_path = ROOT / 'build/xnu/ios-obj/DEVELOPMENT_ARM64_BCM2837/iokit/DEVELOPMENT/IOPlatformExpert.cpo.json'
    if not record_path.is_file():
        raise SystemExit(f'compile record missing: {record_path} (run the bootstrap pass first)')
    record = json.loads(record_path.read_text().strip().rstrip(','))
    out = ROOT / 'build' / 'liuqin-link-stubs'
    out.mkdir(parents=True, exist_ok=True)
    destination = out / 'LinkStubs.o'
    arguments = record['arguments']
    command = []
    index = 0
    while index < len(arguments):
        value = arguments[index]
        if value == record['file']:
            command.append(str(source))
        elif value == '-o':
            command.extend(['-o', str(destination)])
            index += 1
        elif value == '-Xclang' and arguments[index + 1].startswith('-W'):
            index += 1
        elif not value.startswith('-W'):
            command.append(value)
        index += 1
    command.extend(['-Wall', '-Wextra', '-Werror', '-Wno-unused-parameter',
                    '-I', str(ROOT / '.cache/xnu-work/osfmk')])
    (out / 'compile-command.json').write_text(json.dumps(command, indent=2) + '\n')
    result = subprocess.run(command, cwd=record['directory'],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    (out / 'compile.log').write_text(result.stdout)
    if result.returncode:
        raise SystemExit(result.stdout[-3500:])
    check_object(destination.read_bytes(), 'LinkStubs')
    archive = out / 'libLiuqinLinkStubs.a'
    archive.unlink(missing_ok=True)
    subprocess.run(['xcrun', 'ar', 'rcs', archive, destination], check=True)
    print(f'LinkStubs: -Werror build and object audit passed; archive {archive}')


if __name__ == '__main__':
    main()
