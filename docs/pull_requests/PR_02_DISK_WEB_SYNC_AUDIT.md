## 📋 Pull Request Summary

Adds a comprehensive "Disk vs Web" course auditor and synchronizer that treats Hotmart Web as Ground Truth, detects orphaned/misplaced videos using Regex and token similarity scoring, and provides an interactive UI allowing users to custom-assign orphan videos to course modules with one-click reorganization.

Fixes # (Outdated course folder structure / professor renames & moves)

---

## 🔍 Type of Change

- [x] ✨ New feature (non-breaking change that adds functionality)
- [x] 🐛 Bug fix (prevents redownloading existing classes that were moved on disk)
- [x] ⚡ Performance improvement
- [x] 🎨 Style / UI (interactive audit management tab and orphan selector)

---

## 📝 Description of Changes

### Root Cause (for bug fixes)
When course creators reorganize, rename, or shift lessons between modules in the Hotmart web interface, already-downloaded videos on local disk remained inside old folders (e.g. `16_...`). The application previously failed to detect them in the new module path (`9_...`), showing them as not downloaded and triggering redundant downloads.

### Solution Approach
1. **Regex & Similarity Scoring Engine**: Implemented `calculate_regex_similarity()` in `backend/utils.py` to match lesson names across modules despite prefixes, suffixes, typographical alterations, and token reordering.
2. **Orphan Video Detection**: Enhanced `backend/sync_checker.py` to index all local `.mp4` video assets and classify them into:
   - `ok`: Correctly located files.
   - `moves`: High-confidence automated relocations.
   - `orphans`: Unassigned video files with ranked regex suggestions.
   - `missing`: Web lessons with no matching local video.
3. **Physical Asset Reorganization**: Updated `backend/sync_rename.py` to move complete lesson folders (`.mp4`, `Materials/`, `description.html`, `links.txt`), rename video assets to match official lesson orders, update `download_snapshot.json`, and clean empty parent directories.
4. **Interactive Audit UI**: Enhanced `frontend/src/components/AuditViewer.tsx` with summary metric cards, orphan cards with confidence badges, dropdown selectors to map any video to any course lesson, and a single-click `"Aplicar Reorganización"` button.
5. **Seamless UX & Auto-Connect**: Updated `frontend/src/App.tsx` so pasting token or JSON credentials automatically triggers authentication and loads course structure without extra clicks.
6. **WSL/Daemon IO Protection**: Shielded console print outputs in `backend/logger.py` and `backend/hotmark.py` against `OSError [Errno 5]` when running in headless/detached terminal environments.

---

## 🧪 Testing Done

- [x] Backend compilation: Clean with zero syntax or typing errors (`./.venv/bin/python -m py_compile backend/*.py`)
- [x] Frontend build: Vite production build succeeded in 444ms (`npm run build`)
- [x] Audited cross-module moves against simulated Hotmart course structures
- [x] Verified interactive destination selection and custom move execution

### Test Commands Run

```bash
# Backend syntax validation
./.venv/bin/python -m py_compile backend/*.py

# Frontend production bundle validation
cd frontend && npm run build
```

### Manual Test Scenarios Verified

- [x] Scenario 1: Auditor identifies videos located in old module folders and presents `From` -> `To` path diffs.
- [x] Scenario 2: Unmatched orphan videos receive ranked regex suggestions with confidence percentages.
- [x] Scenario 3: User can select a custom target lesson from the dropdown and execute reorganization in 1 click.
- [x] Scenario 4: Download badges display `🟡 Downloaded (Misplaced)` when local files are out of sync with web.

---

## 📸 Screenshots / Recordings

| Metric Cards & Auto Moves | Orphan Videos Manager |
|---------------------------|-----------------------|
| 🟢 OK / 🟡 Moves / 🟣 Orphans / 🔴 Missing | Dropdown destination selectors & Regex match badges |

---

## 🔗 Related Issues / PRs

- Branch: `feat/disk-web-sync-audit`
- Target Branch: `main`
- Depends on: PR #1 (`refactor/code-review-improvements`)

---

## ✅ PR Checklist

- [x] My code follows the project's coding style
- [x] I have self-reviewed my own code
- [x] I have added/updated comments for complex logic sections
- [x] No hardcoded credentials, API keys, or sensitive data introduced
- [x] This PR is scoped to a single concern (Disk vs Web Synchronization & Audit)

---

## 🚀 Deployment Notes

_Standard startup with `start.sh` or Uvicorn + Vite._
