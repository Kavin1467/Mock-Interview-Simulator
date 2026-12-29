# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller --onedir spec for the Mock Interview Simulator FastAPI AI sidecar.

Usage (from backend/):
    .venv\\Scripts\\pyinstaller.exe --noconfirm --clean pyinstaller\\sidecar.spec

Key packaging notes:
- Uses ONEDIR (bundled into electron-builder extraResources/sidecar) for fast ~1-2s startup
  and fewer antivirus false positives compared to --onefile.
- Deduplicates OpenCV: mediapipe pulls opencv-contrib-python; uninstall opencv-python-headless
  before running PyInstaller in release builds to avoid copying ~50 MB of duplicate DLLs.
- Lazy-downloaded AI weights (all-MiniLM-L6-v2, faster-whisper tiny/base, face_landmarker.task)
  stay outside the exe in %APPDATA%\\MockInterviewSimulator\\models\\.
"""

from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules

backend_root = Path(SPECPATH).parent

datas = []
binaries = []
hiddenimports = [
    # Uvicorn / FastAPI dynamic imports
    "uvicorn.logging",
    "uvicorn.loops",
    "uvicorn.loops.auto",
    "uvicorn.protocols",
    "uvicorn.protocols.http",
    "uvicorn.protocols.http.h11_impl",
    "uvicorn.protocols.http.httptools_impl",
    "uvicorn.protocols.websockets",
    "uvicorn.protocols.websockets.websockets_impl",
    "uvicorn.lifespan",
    "uvicorn.lifespan.on",
    "multipart",
    # Document parsers
    "pymupdf",
    "fitz",
    "docx",
    "lxml",
    "lxml.etree",
    "lxml._elementpath",
    # Vector store & CV
    "faiss",
    "faiss.swigfaiss",
    "cv2",
    "mediapipe",
    # Voice (STT / SAPI5 TTS)
    "faster_whisper",
    "ctranslate2",
    "av",
    "pyttsx3",
    "pyttsx3.drivers",
    "pyttsx3.drivers.sapi5",
    "comtypes",
    "win32com.client",
    "pythoncom",
    # Reports & sandbox utils
    "reportlab",
    "reportlab.graphics.barcode",
    "psutil",
]

for pkg in ("mediapipe", "docx", "pymupdf", "faster_whisper", "reportlab"):
    try:
        datas += collect_data_files(pkg)
    except Exception:
        pass

for pkg in ("mediapipe", "cv2", "faiss", "ctranslate2"):
    try:
        binaries += collect_dynamic_libs(pkg)
    except Exception:
        pass

hiddenimports += collect_submodules("app")

a = Analysis(
    [str(backend_root / "sidecar_entry.py")],
    pathex=[str(backend_root)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "PyQt5", "PyQt6", "PySide2", "PySide6", "IPython", "pytest"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="interview-sidecar",
    icon=str(backend_root.parent / "build" / "icon.ico"),
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,  # Set True temporarily when diagnosing a sidecar crash
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="interview-sidecar",
)
