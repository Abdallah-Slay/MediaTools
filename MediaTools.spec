# -*- mode: python ; coding: utf-8 -*-
# Build on the target operating system; PyInstaller does not cross-compile.
import sys
import os

ICON_PATH = "icon.ico" if sys.platform == "win32" else None
MAC_ICON_PATH = "icon.icns" if sys.platform == "darwin" and os.path.exists("icon.icns") else None
from PyInstaller.utils.hooks import collect_all

# Collect data files (only include if they exist)
datas = []
if os.path.exists('README.md'):
    datas.append(('README.md', '.'))
if os.path.exists('LICENSE'):
    datas.append(('LICENSE', '.'))
if os.path.exists('icon.ico'):
    datas.append(('icon.ico', '.'))

binaries = []
hiddenimports = ['customtkinter', 'CTkMessagebox', 'tkinter', 'PIL._tkinter_finder']
tmp_ret = collect_all('customtkinter')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('CTkMessagebox')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]

for tool in ("yt-dlp", "ffmpeg", "ffprobe"):
    executable = tool + ".exe" if sys.platform == "win32" else tool
    tool_path = os.path.join("vendor", "tools", executable)
    if os.path.isfile(tool_path):
        binaries.append((tool_path, "tools"))

notices_path = os.path.join("vendor", "THIRD_PARTY_NOTICES.txt")
if os.path.isfile(notices_path):
    datas.append((notices_path, "."))

a = Analysis(
    ['media_tools.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

if sys.platform == "darwin":
    exe = EXE(
        pyz,
        a.scripts,
        [],
        exclude_binaries=True,
        name="MediaTools",
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=True,
        console=False,
        disable_windowed_traceback=False,
        argv_emulation=False,
        target_arch=None,
        codesign_identity=None,
        entitlements_file=None,
        icon=None,
    )
    coll = COLLECT(
        exe,
        a.binaries,
        a.datas,
        strip=False,
        upx=True,
        name="MediaTools",
    )
    app = BUNDLE(
        coll,
        name="MediaTools.app",
        icon=MAC_ICON_PATH,
        bundle_identifier="com.abdallahslay.mediatools",
    )
else:
    exe = EXE(
        pyz,
        a.scripts,
        a.binaries,
        a.datas,
        [],
        name="MediaTools",
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=True,
        upx_exclude=[],
        runtime_tmpdir=None,
        console=False,
        disable_windowed_traceback=False,
        argv_emulation=False,
        target_arch=None,
        codesign_identity=None,
        entitlements_file=None,
        icon=ICON_PATH,
    )
