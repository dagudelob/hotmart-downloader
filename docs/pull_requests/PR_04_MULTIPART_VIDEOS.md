## 📋 Pull Request Summary

Lessons that contain more than one Hotmart video now save each video as its own `{order}.{slug}.mp4` file. Later parts no longer replace the earlier ones.

Fixes # (issue)

---

## 🔍 Type of Change

- [x] 🐛 Bug fix (non-breaking change that fixes an issue)
- [ ] ✨ New feature (non-breaking change that adds functionality)
- [ ] 💥 Breaking change (fix or feature that causes existing functionality to change)
- [ ] 🎨 Style / UI (visual or design changes, no logic change)
- [ ] ♻️ Refactor (code restructuring, no functional change)
- [ ] 📦 Dependency update
- [ ] 📝 Documentation only
- [ ] 🔒 Security fix
- [ ] ⚡ Performance improvement
- [ ] 🧪 Tests only

---

## 📝 Description of Changes

`download_class_video` wrote every media of a lesson to one path, `{order}.{lesson}.mp4`, and skipped the whole lesson when that file already existed. A lesson with several videos kept only the last part.

A single-video lesson still uses `{order}.{lesson-slug}.mp4`, for example `2.introduction.mp4`. A lesson with several videos uses the same pattern with each media title, for example:

- `2.introduction-pt-1.mp4`
- `2.introduction-pt-2.mp4`

The media title is slugified like every other lesson name. A leading copy of the lesson order and a trailing `.mp4` are removed first, so the extension does not become part of the slug. Each part is skipped only when that exact file is already present. HLS segments for each media go in their own temp directory. The disk audit, rename, and name normalizer leave a class folder that already has several `.mp4` files as separate videos.

### Root Cause (for bug fixes)

Hotmart exposes every video of a lesson in `medias`, and the downloader already looped over that list. The output path was computed once from the lesson order and lesson title, and `ffmpeg -y` wrote every part to it. The existence check returned before the loop, so a later run treated one saved part as the whole lesson.

A lesson whose `medias` list contained two videos was saved twice to the same `{order}.{lesson}.mp4`. The second download replaced the first file.

### Solution Approach

Keep the project's existing `{order}.{slug}.mp4` filename. The lesson title stays the slug when there is one video. When there are several, each Hotmart media title becomes the slug, which already distinguishes parts such as "pt 1" and "pt 2". A generic title falls back to `{order}.{lesson}-pt-{n}.mp4`. An old single file is left in place and is not treated as a completed multi-video lesson.

---

## 🧪 Testing Done

- [ ] All existing unit tests pass (`PYTHONPATH=. .venv/bin/pytest tests/ -v`)
- [ ] New unit tests written for this change
- [ ] Manually verified in browser (Chrome / Firefox)
- [x] Tested in Docker (`docker-compose up`)

### Test Commands Run

```bash
python3 -m py_compile backend/utils.py backend/hotmark.py backend/normalizer_names.py backend/sync_rename.py backend/sync_checker.py
```

The filename helper was also checked with generic titles:

- one video, lesson "Introduction" → `2.introduction.mp4`
- media title `2. Introduction pt 1.mp4` → `2.introduction-pt-1.mp4`
- media title `2. Introduction pt 2.mp4` → `2.introduction-pt-2.mp4`

### Manual Test Scenarios Verified

- [x] Scenario 1: Docker logs for a lesson with two medias showed both downloads writing to the same `{order}.{lesson}.mp4`. The second download replaced the first file.
- [x] Scenario 2: After rebuilding the backend and downloading that lesson again, the class folder contains one `{order}.{media-slug}.mp4` per part instead of a single overwritten file.

---

## 📸 Screenshots / Recordings

| Before | After |
|--------|-------|
| _N/A_ | _N/A_ |

---

## 🔗 Related Issues / PRs

- Closes #
- Related to #

---

## ✅ PR Checklist

- [x] My code follows the project's coding style (English-only variable names, comments, docstrings)
- [x] I have self-reviewed my own code
- [x] I have added/updated comments for complex logic sections
- [ ] I have updated the `README.md` if this changes any documented behavior
- [ ] I have added tests that prove my fix/feature works
- [ ] New and existing unit tests pass locally (`13/13 passed`)
- [x] No hardcoded credentials, API keys, or sensitive data introduced
- [x] This PR is scoped to a single concern (not a "catch-all" PR)

The README still documents `{module_number}.{class_number}.mp4`. This change follows the descriptive `{order}.{slug}.mp4` names the downloader and normalizer already write. No new tests were added because the repository has no test suite.

---

## 🚀 Deployment Notes

Rebuild the backend image so the running container picks up the change:

```bash
docker compose up -d --build backend
```

Sign in again after the rebuild, remove the old lesson folder, and download the lesson again. A file left over from the single-file downloader is not deleted. After the separate parts are saved, that old file can be removed.
