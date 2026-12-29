<p align="center">
  <img src="build/logo-readme.png" alt="Interview Simulator Logo" width="112" />
</p>

# Interview Simulator

An offline-capable, privacy-first Windows desktop application (`.exe` NSIS installer) that ingests your own **Resume/CV, Job Description, Project Reports, and Study Notes** to run realistic technical and behavioral interviews with real-time scoring across three pillars:

1. **Technical & Coding Accuracy (45%)** — Local RAG (`pymupdf`, `python-docx`, `faiss-cpu`), Automated Answer Scoring (AES), timed MCQs, and sandboxed live coding (`Python`, `Java`, `C++`, `JavaScript`).
2. **Communication & Verbal Delivery (30%)** — Local `faster-whisper` STT + Windows SAPI5 `pyttsx3` TTS, WPM pace, filler words, pause ratio, vocabulary TTR, and STAR-method detection.
3. **Non-Verbal Behavior & Attitude (25%)** — Local OpenCV / MediaPipe analysis over `/ws/behavior` (~500ms JSON telemetry, zero raw video saved).

> Full architecture blueprint: Electron + React + Vite + Tailwind + Zustand + Recharts + Monaco + FastAPI Sidecar + SQLite (`%APPDATA%\MockInterviewSimulator\interview_data.db`).

---

## Prerequisites (Local Development)

- **Python 3.12** (already configured in `backend\.venv`)
- **Node.js LTS (20+)** (required to run `npm install`, `npm run dev`, and `electron-builder`)
- **Optional coding toolchains:** JDK (`javac`/`java`), `g++`, `node` — auto-detected on startup

## Running in Development

```powershell
# 1. Install frontend & Electron deps (requires Node.js LTS)
npm install

# 2. Launch Vite + Electron + FastAPI Sidecar
.\scripts\dev.ps1
```

## Running Backend Verification Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

## Building the Windows `.exe` Installer (NSIS)

```powershell
# Builds PyInstaller --onedir sidecar -> React UI -> Electron -> NSIS .exe in release/
.\scripts\build-installer.ps1
```

### Packaging Size Tip
`mediapipe` depends on `opencv-contrib-python`. Before running a release sidecar build, you can remove the duplicate `opencv-python-headless` wheel (`uv pip uninstall opencv-python-headless`) to trim ~45 MB from the packaged sidecar folder.

## Optional Local AI Model Upgrades (Stored in `%APPDATA%\MockInterviewSimulator\models\`)
- **Dense Embeddings:** Install `sentence-transformers` (with CPU-only PyTorch) and cache `all-MiniLM-L6-v2` under `models\sentence-transformers\`; otherwise the app runs immediately on its deterministic 384-dim offline embedder.
- **MediaPipe 468-Landmark Face Mesh:** Place `face_landmarker.task` under `models\mediapipe\`; otherwise `FaceBehaviorAnalyzer` falls back seamlessly to OpenCV Haar heuristics.
- **Whisper Offline STT:** `faster-whisper` (`tiny`/`base`) caches weights under `models\faster-whisper\`.
