## 📋 Pull Request Summary

Comprehensive refactoring and stability hardening of the Hotmart Downloader backend and frontend, resolving process-wide directory mutation bugs, WebSocket event loop collisions, slow sequential HLS video downloads, and modularizing the monolithic React frontend into reusable components.

Fixes # (Code Review Action Plan P0/P1/P2)

---

## 🔍 Type of Change

- [x] 🐛 Bug fix (non-breaking change that fixes an issue)
- [x] ⚡ Performance improvement
- [x] ♻️ Refactor (code restructuring, no functional change)
- [x] 🎨 Style / UI (visual or design changes, no logic change)
- [x] 🔒 Security fix

---

## 📝 Description of Changes

### Root Cause (for bug fixes)
1. **`os.chdir("temp")` Process Mutation**: `os.chdir` changed the global working directory during downloads, causing relative file operations (like `.env`, `log.txt`, and temporary segments) in concurrent background threads to fail.
2. **WebSocket Concurrency Collision**: Background threads created ad-hoc event loops (`asyncio.new_event_loop()`), leading to loop collisions when emitting progress messages to active FastAPI WebSocket clients.
3. **Slow Video Segment Downloads**: HLS `.ts` video segments were fetched sequentially over single HTTP requests, leaving network bandwidth underutilized.
4. **Fragile Subprocess Execution**: `ffmpeg` was invoked with string concatenation and `shell=True`.
5. **Monolithic Frontend**: `App.tsx` exceeded 1,190 lines with all credentials, modals, accordions, and audit controls tightly coupled.

### Solution Approach
1. **Directory-Safe Subprocess**: Removed `os.chdir` completely in `backend/hotmark.py`. Replaced with `subprocess.run(ffmpeg_cmd, cwd=temp_abs)` using explicit argument lists (`shell=False`).
2. **Thread-Safe WebSocket Broadcasting**: Captured `main_loop` during FastAPI startup in `backend/main.py` and dispatched events via `asyncio.run_coroutine_threadsafe(broadcast_progress(...), main_loop)`.
3. **Multi-Threaded HLS Downloads**: Parallelized `.ts` segment downloads with `ThreadPoolExecutor(max_workers=8)` and synchronized progress tracking in `backend/hotmark.py`.
4. **Non-Blocking Endpoints**: Wrapped sync subprocess calls in `main.py` with `await asyncio.to_thread(...)`.
5. **Unified Environment Configuration**: Centralized `.env` path resolution via `get_env_file_path()` in `backend/utils.py`.
6. **Decoupled React Architecture**: Split `frontend/src/App.tsx` into modular components (`Navbar`, `AuthCard`, `TokenScriptModal`, `ModuleList`, `LessonItem`, `DownloadActions`, `AuditViewer`, `LogsViewer`) and shared interfaces in `types.ts`.

---

## 🧪 Testing Done

- [x] All Python backend modules compile cleanly (`./.venv/bin/python -m py_compile backend/*.py`)
- [x] Frontend TypeScript type-checking and production bundle pass (`npm run build` / `tsc -b && vite build`)
- [x] Verified running locally on FastAPI (port 8000) and Vite (port 5173)

### Test Commands Run

```bash
# Backend compilation validation
./.venv/bin/python -m py_compile backend/*.py

# Frontend TypeScript and bundle validation
cd frontend && npm run build
```

### Manual Test Scenarios Verified

- [x] Scenario 1: FastAPI root endpoint (`GET /`) returns online status with `.env` token detection.
- [x] Scenario 2: Frontend builds in <800ms and serves UI on `http://localhost:5173`.
- [x] Scenario 3: Real-time progress updates stream without WebSocket loop errors.

---

## 📸 Screenshots / Recordings

| Before | After |
|--------|-------|
| 1,190-line monolithic `App.tsx` | Modular component architecture in `frontend/src/components/` |

---

## 🔗 Related Issues / PRs

- Branch: `refactor/code-review-improvements`
- Target Branch: `main`

---

## ✅ PR Checklist

- [x] My code follows the project's coding style
- [x] I have self-reviewed my own code
- [x] I have added/updated comments for complex logic sections
- [x] No hardcoded credentials, API keys, or sensitive data introduced
- [x] This PR is scoped to a single concern (Code review refactoring & hardening)

---

## 🚀 Deployment Notes

_Standard startup with `start.sh` or Uvicorn + Vite._
