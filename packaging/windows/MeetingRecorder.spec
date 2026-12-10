# -*- mode: python ; coding: utf-8 -*-
# 윈도우판 묶기: pyinstaller packaging/windows/MeetingRecorder.spec --noconfirm
#   → dist/MeetingRecorder/MeetingRecorder.exe (설치 파일은 installer.iss로 만든다)
import os

from PyInstaller.utils.hooks import collect_all, collect_data_files

ROOT = os.path.abspath(os.path.join(SPECPATH, "..", ".."))

datas = [
    (os.path.join(ROOT, "meetrec", "console.html"), "meetrec"),
    (os.path.join(ROOT, "config.example.yaml"), "."),
]
binaries = []
hiddenimports = ["pystray._win32", "meetrec.transcribe_worker_fw", "meetrec.winselftest", "meetrec.winapp"]
for pkg in ("faster_whisper", "ctranslate2", "av", "webview", "onnxruntime", "tokenizers", "pyaudiowpatch",
            "clr_loader", "pythonnet"):
    try:
        d, b, h = collect_all(pkg)
    except Exception as e:  # 설치돼 있지 않은 선택 패키지
        print(f"collect_all({pkg}) 건너뜀: {e}")
        continue
    datas += d
    binaries += b
    hiddenimports += h
datas += collect_data_files("googleapiclient")  # Gmail·캘린더 API 문서 (오프라인)

a = Analysis(
    [os.path.join(ROOT, "win_main.py")],
    pathex=[ROOT],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["tkinter", "mlx", "mlx_whisper", "rumps", "objc", "AppKit", "Foundation", "torch", "matplotlib",
              "scipy", "IPython", "pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="MeetingRecorder",
    console=False,
    icon=os.path.join(ROOT, "build", "icon.ico"),
)
coll = COLLECT(exe, a.binaries, a.datas, name="MeetingRecorder")
