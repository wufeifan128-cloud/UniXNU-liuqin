#!/usr/bin/env python3
"""Compile the liuqin link stubs (package/LinkStubs.cpp) into an archive.

The patched XNU calls native_* platform functions (display probe, RAM block,
verified boot, exit trace), but the liuqin device repository has no package/
yet, so nothing defines them and the kernel link fails. This script compiles
the minimal bring-up stubs in package/LinkStubs.cpp into
build/liuqin-link-stubs/libLiuqinLinkStubs.a, which the defconfig force-loads
via CONFIG_XNU_EXTRA_LD_ARCHIVES. The stubs only make the kernel LINK; they
are not real implementations (see LinkStubs.cpp).

It also creates empty placeholder archives for the three feature archives
the OWNER chain forces on but liuqin does not build yet:

  build/software-aes/libSoftwareAES.a
      CONFIG_XNU_NATIVE_AES (required by NATIVE_VIRTIO_BLOCK)
  build/native-virtio-block-verified-bundle/libNativeVirtioBlock.a
      CONFIG_XNU_NATIVE_VIRTIO_BLOCK_ARCHIVE (required by OWNER_ROOT_TRUST)
  build/verified-root-os-xnu-bundle/libVerifiedRootProbe.a
      CONFIG_XNU_VERIFIED_ROOT_ARCHIVE (required by OWNER_ROOT_AUDIT)

The driver refuses to start the real link while any *_ARCHIVE config path
is missing, and the baseline script force-loads each of these. The
placeholders contain one empty object and define no symbols; every
native_* symbol the kernel references currently comes from LinkStubs.cpp.
TODO(liuqin): replace with the real SoftwareAES / VirtioMmioBlock /
VerifiedRoot builds (or the UFS source-storage path) once storage bring-up
starts. Do NOT treat a kernel linked against these placeholders as having
working AES, virtio block or verified boot.

Builds with the same compile record as build-arm-driver.py (the
IOPlatformExpert record from the bootstrap pass), so the objects carry the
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

# Empty bring-up placeholders for feature archives liuqin does not build
# yet. Paths must match configs/liuqin_defconfig (*_ARCHIVE) and the
# baseline script defaults (software-aes).
PLACEHOLDER_ARCHIVES = [
    'build/software-aes/libSoftwareAES.a',
    'build/native-virtio-block-verified-bundle/libNativeVirtioBlock.a',
    'build/verified-root-os-xnu-bundle/libVerifiedRootProbe.a',
]

EMPTY_STUB_SOURCE = """\
// Empty bring-up placeholder object for feature archives liuqin does not
// build yet (SoftwareAES, VirtioMmioBlock verified bundle, VerifiedRoot
// probe). Defines no symbols on purpose: the native_* symbols the kernel
// references come from package/LinkStubs.cpp. See
// scripts/build-liuqin-link-stubs.py.
"""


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


def compile_with_record(record, source, destination, out):
    """Compile one source file replaying the bootstrap compile record."""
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
    (out / f'{destination.stem}-compile-command.json').write_text(
        json.dumps(command, indent=2) + '\n')
    result = subprocess.run(command, cwd=record['directory'],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    (out / f'{destination.stem}-compile.log').write_text(result.stdout)
    if result.returncode:
        raise SystemExit(result.stdout[-3500:])
    check_object(destination.read_bytes(), destination.stem)


def make_archive(archive, member):
    archive.parent.mkdir(parents=True, exist_ok=True)
    archive.unlink(missing_ok=True)
    subprocess.run(['xcrun', 'ar', 'rcs', archive, member], check=True)


def main():
    source = find_stub()
    record_path = ROOT / 'build/xnu/ios-obj/DEVELOPMENT_ARM64_BCM2837/iokit/DEVELOPMENT/IOPlatformExpert.cpo.json'
    if not record_path.is_file():
        raise SystemExit(f'compile record missing: {record_path} (run the bootstrap pass first)')
    record = json.loads(record_path.read_text().strip().rstrip(','))
    out = ROOT / 'build' / 'liuqin-link-stubs'
    out.mkdir(parents=True, exist_ok=True)

    destination = out / 'LinkStubs.o'
    compile_with_record(record, source, destination, out)
    archive = out / 'libLiuqinLinkStubs.a'
    make_archive(archive, destination)
    print(f'LinkStubs: -Werror build and object audit passed; archive {archive}')

    # Empty placeholders for the feature archives the OWNER chain forces on.
    empty_source = out / 'EmptyArchiveStub.cpp'
    empty_source.write_text(EMPTY_STUB_SOURCE)
    empty_object = out / 'EmptyArchiveStub.o'
    compile_with_record(record, empty_source, empty_object, out)
    for relative in PLACEHOLDER_ARCHIVES:
        placeholder = ROOT / relative
        make_archive(placeholder, empty_object)
        print(f'LinkStubs: empty placeholder archive {placeholder}')


if __name__ == '__main__':
    main()
