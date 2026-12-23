#!/usr/bin/env -S PYTHONPATH=../../../tools/extract-utils python3
#
# SPDX-FileCopyrightText: 2024 The LineageOS Project
# SPDX-License-Identifier: Apache-2.0
#

from pathlib import Path
from shutil import copyfile
from zipfile import ZipFile

from extract_utils.fixups_blob import (
    blob_fixup,
    blob_fixups_user_type,
)
from extract_utils.fixups_lib import (
    lib_fixups,
    lib_fixups_user_type,
)
from extract_utils.main import (
    ExtractUtils,
    ExtractUtilsModule,
)

namespace_imports = [
    'device/xiaomi/dash',
    'device/xiaomi/dash-miuicamera',
    'vendor/xiaomi/dash'
]


def patch_camera(ctx, file, file_path, *args, tmp_dir=None, **kwargs):
    patched = Path(tmp_dir) / 'MiuiCamera.apk'
    copyfile(file_path, patched)
    blob_fixup().apktool_patch('patches').run(ctx, file, str(patched))

    # Apktool materializes res/ even with --no-res. On case-insensitive
    # filesystems some OS4 names collide. Keep the stock resource table valid.
    with ZipFile(file_path) as stock, ZipFile(patched, 'a') as output:
        names = set(output.namelist())
        for entry in stock.infolist():
            name = entry.filename
            if not name.startswith('res/'):
                continue
            if name not in names:
                output.writestr(entry, stock.read(name))
            elif output.getinfo(name).CRC != entry.CRC:
                raise ValueError(f'Unexpected resource change: {name}')

    copyfile(patched, file_path)


def lib_fixup_system_ext_suffix(lib: str, partition: str, *args, **kwargs):
    return f'{lib}-{partition}' if partition == 'system_ext' else None


lib_fixups: lib_fixups_user_type = {
    **lib_fixups,
    ('vendor.mediatek.hardware.camera.isphal@1.0',
     'vendor.mediatek.hardware.camera.isphal-V1-ndk',
     'vendor.xiaomi.hardware.bgservice@1.0'): lib_fixup_system_ext_suffix
}

blob_fixups: blob_fixups_user_type = {
    # Keep the existing AOSP getANativeWindow vtable adjustment scoped to
    # the call sequence in the Global 4.0.2.0 camera library.
    'system_ext/lib64/libcamera_algoup_jni.xiaomi.so': blob_fixup()
        .sig_replace('08 AD 40 F9 E5 03 1F 2A 00 01 3F D6', '08 A9 40 F9'),
    'system/priv-app/MiuiCamera/MiuiCamera.apk': blob_fixup()
        .call(patch_camera),
}  # fmt: skip

module = ExtractUtilsModule(
    'dash-miuicamera',
    'xiaomi',
    blob_fixups=blob_fixups,
    lib_fixups=lib_fixups,
    namespace_imports=namespace_imports,
)

if __name__ == '__main__':
    utils = ExtractUtils.device(module)
    utils.run()
