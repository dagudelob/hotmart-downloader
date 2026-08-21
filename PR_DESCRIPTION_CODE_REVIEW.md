## 📋 Pull Request Summary

Comprehensive refactoring and hardening of the Hotmart downloader backend and frontend, resolving process-wide directory mutation bugs, race conditions in WebSocket concurrency, slow sequential HLS video segment downloads, and modularizing the frontend into maintainable React components.

Fixes # (code review findings)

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
1. **`os.chdir("temp")` Process Mutation**: When multiple downloads or API requests occurred concurrently, `os.chdir` changed the working directory process-wide, causing relative file lookups (like `.env`, `log.txt`, and temporary files) to fail unpredictably.
2. **WebSocket Event Loop Conflicts**: Background download worker threads created isolated event loops (`asyncio.new_event_loop()`), leading to event loop collisions when trying to broadcast messages across clients on Uvicorn's main event loop.
3. **Slow Video Downloads**: HLS `.ts` segments were downloaded sequentially one-by-one over single HTTP requests, wasting bandwidth and significantly slowing down course downloads.
4. **Shell Injection & Fragility in FFMPEG**: FFMPEG command was constructed using string concatenation with `shell=True`.
5. **Monolithic Frontend**: `App.tsx` exceeded 1,190 lines with all state, modals, tabs, and components tightly coupled in one file.

### Solution Approach
1. **Safe Subprocess Invocations**: Removed `os.chdir` completely in [`backend/hotmark.py`](file:///home/dagudelo/code/Projects/friday/hotmart-downloader/backend/hotmark.py). Replaced with `subprocess.run(ffmpeg_cmd, cwd=temp_abs)` using explicit argument lists (`shell=False`).
2. **Thread-Safe WebSocket Broadcasting**: Captured `main_loop` during FastAPI startup and used `asyncio.run_coroutine_threadsafe(broadcast_progress(...), main_loop)` to safely dispatch progress events from worker threads.
3. **Parallel HLS Downloads**: Implemented `ThreadPoolExecutor(max_workers=8)` in [`backend/hotmark.py`](file:///home/dagudelo/code/Projects/friday/hotmart-downloader/backend/hotmark.py) with automatic retries for segment downloads.
4. **Non-Blocking Endpoints**: Wrapped synchronous `subprocess.run` calls in `main.py` using `asyncio.to_thread`.
5. **Unified `.env` Path Resolution**: Added `get_env_file_path()` in [`backend/utils.py`](file:///home/dagudelo/code/Projects/friday/hotmart-downloader/backend/utils.py) to resolve `.env` deterministically from any working directory.
6. **Frontend Modularization**: Decomposed [`frontend/src/App.tsx`](file:///home/dagudelo/code/Projects/friday/hotmart-downloader/frontend/src/App.tsx) into dedicated components in `frontend/src/components/` (`Navbar`, `AuthCard`, `TokenScriptModal`, `ModuleList`, `LessonItem`, `DownloadActions`, `AuditViewer`, `LogsViewer`) and shared interfaces in `types.ts`.

---

## 🧪 Testing Done

- [x] All Python modules compiled cleanly with zero syntax/type errors (`./.venv/bin/python -m py_compile backend/*.py`)
- [x] Frontend TypeScript type-checking and production build succeeded (`npm run build` / `tsc -b && vite build`)
- [x] Manually verified FastAPI backend and Vite frontend running locally on ports 8000 and 5173

### Test Commands Run

```bash
# Backend syntax & bytecode validation
./.venv/bin/python -m py_compile backend/*.py

# Frontend TypeScript & Vite bundle validation
cd frontend && npm run build
```

### Manual Test Scenarios Verified

- [x] Scenario 1: FastAPI root endpoint (`GET /`) returns status online with token detection.
- [x] Scenario 2: Frontend dev server builds and serves single-page app on `http://localhost:5173`.
- [x] Scenario 3: WebSocket connection establishes without event loop errors.

---

## 📸 Screenshots / Recordings

| Before | After |
|--------|-------|
| Monolithic 1,190-line `App.tsx` | Modular components in `src/components/` & clean `App.tsx` |

---

## 🔗 Related Issues / PRs

- Refactor branch: `refactor/code-review-improvements`

---

## ✅ PR Checklist

- [x] My code follows the project's coding style (English-only variable names, comments, docstrings)
- [x] I have self-reviewed my own code
- [x] I have added/updated comments for complex logic sections
- [x] No hardcoded credentials, API keys, or sensitive data introduced
- [x] This PR is scoped to a single concern (Code review refactoring and stability)

---

## 🚀 Deployment Notes

_None required. Standard deployment with `start.sh` or Uvicorn + Vite._
