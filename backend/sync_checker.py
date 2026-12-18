import os
import sys
import json
from dotenv import load_dotenv

# Ensure we can import from local files
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from utils import (
    slugify, clean_slug_name, get_env_file_path, resolve_course_folder,
    calculate_regex_similarity, list_multipart_videos
)
from hotmark import fetch_course_navigation

load_dotenv(dotenv_path=get_env_file_path())


def _is_attachment_video(path):
    """Lesson files live in Materials/. They are not class videos."""
    return "Materials" in os.path.normpath(path).split(os.sep)


def _nonempty_mp4s(directory):
    if not directory or not os.path.isdir(directory):
        return []
    found = []
    for name in os.listdir(directory):
        if not name.endswith(".mp4"):
            continue
        path = os.path.join(directory, name)
        try:
            if os.path.isfile(path) and os.path.getsize(path) > 0:
                found.append(path)
        except OSError:
            continue
    return sorted(found)


def bootstrap_snapshot(first_folder, course_structure, snapshot_path):
    """
    Initializes the snapshot file mapping lesson_id to file_size and path
    by scanning the disk for matching files.
    Strictly adheres to Web Ground Truth.
    """
    print("[INFO] Bootstrapping local download snapshot from existing disk files...")
    snapshot = {}
    
    # Cache all .mp4 files on disk with their sizes
    disk_files = []
    for root, _, files in os.walk(first_folder):
        if _is_attachment_video(root):
            continue
        for f in files:
            if f.endswith(".mp4"):
                path = os.path.join(root, f)
                try:
                    size = os.path.getsize(path)
                    if size > 0:
                        disk_files.append((path, size, os.path.basename(root), f))
                except Exception:
                    pass

    # Attempt to match API structure with disk files
    for mod_order in sorted(course_structure.keys()):
        for mod_name, lessons in course_structure[mod_order].items():
            mod_slug = f"{slugify(str(mod_order))}_{slugify(mod_name)}"
            for lesson in lessons:
                lesson_order = lesson[0]
                lesson_name = lesson[1]
                lesson_id = str(lesson[2])
                
                class_slug = f"{slugify(str(lesson_order))}.{slugify(lesson_name)}"
                expected_dir = os.path.join(first_folder, mod_slug, class_slug)
                
                found_path = None
                # Direct folder check. Prefer the single-video name, then any class video.
                if os.path.exists(expected_dir):
                    mp4s = _nonempty_mp4s(expected_dir)
                    canonical_name = f"{slugify(str(lesson_order))}.{slugify(lesson_name)}.mp4"
                    canonical_path = os.path.join(expected_dir, canonical_name)
                    if canonical_path in mp4s:
                        found_path = canonical_path
                    elif mp4s:
                        found_path = mp4s[0]
                
                # Check candidate names anywhere on disk matching clean lesson slug
                if not found_path:
                    target_clean = clean_slug_name(lesson_name)
                    for (p, _sz, p_dir, f_name) in disk_files:
                        if target_clean and (target_clean == clean_slug_name(p_dir) or target_clean in clean_slug_name(f_name)):
                            found_path = p
                            break

                if found_path:
                    try:
                        size = os.path.getsize(found_path)
                        snapshot[lesson_id] = {
                            "lesson_name": lesson_name,
                            "file_size": size,
                            "relative_path": os.path.relpath(found_path, first_folder)
                        }
                    except Exception:
                        pass

    with open(snapshot_path, "w", encoding="utf-8") as f:
        json.dump(snapshot, f, indent=2, ensure_ascii=False)
    print(f"[SUCCESS] Snapshot bootstrapped with {len(snapshot)} items.")
    return snapshot


def run_sync_audit(
    auth_session=None,
    course_structure_input=None,
    subdomain=None,
    product_id=None,
    download_dir=None,
    token=None
):
    """
    Core engine performing Disk vs Web Ground Truth comparison.
    Web API is the absolute Ground Truth: filenames and directory structure
    must strictly conform to the Web.
    
    Uses a Size-First Matching Engine:
    1. Direct location check: Does file exist in expected Web path?
    2. Size-First matching: Exact file size (bytes) from snapshot acts as fingerprint,
       validated with token/title similarity.
    3. Module-scoped fallback: For new lessons, match by title strictly within same module.
    4. Unmatched disk files become Orphans (Huérfanos).
    """
    load_dotenv(dotenv_path=get_env_file_path())
    
    if not token:
        token = os.getenv("TOKEN", "").strip()
    if token.startswith("TOKEN="):
        token = token.split("=", 1)[1].strip().strip("\"'")
    if token.startswith("Bearer "):
        token = token.replace("Bearer ", "").strip()
        
    if not subdomain:
        subdomain = os.getenv("SUBDOMAIN", "").strip()
    if not product_id:
        product_id = os.getenv("PRODUCT_ID", "").strip()
    if not download_dir:
        download_dir = os.getenv("DOWNLOAD_DIR", "").strip()

    if not subdomain:
        raise ValueError("SUBDOMAIN must be provided or set in .env")

    first_folder = resolve_course_folder(subdomain, download_dir)

    if not os.path.exists(first_folder):
        os.makedirs(first_folder, exist_ok=True)

    snapshot_path = os.path.join(first_folder, "download_snapshot.json")
    actions_path = os.path.join(first_folder, "sync_actions.json")

    course_structure = {}
    available_destinations = []
    web_modules_list = []

    # If course structure is already provided in memory, use it
    if course_structure_input:
        course_structure = course_structure_input
        for mod_order in sorted(course_structure.keys()):
            for mod_name, lessons in course_structure[mod_order].items():
                mod_slug = f"{slugify(str(mod_order))}_{slugify(mod_name)}"
                web_modules_list.append({
                    "order": mod_order,
                    "name": mod_name,
                    "slug": mod_slug,
                    "clean_slug": clean_slug_name(mod_name)
                })
                for lesson in lessons:
                    page_order = lesson[0]
                    page_name = lesson[1]
                    page_hash = str(lesson[2])
                    
                    class_slug = f"{slugify(str(page_order))}.{slugify(page_name)}"
                    expected_filename = f"{slugify(str(page_order))}.{slugify(page_name)}.mp4"
                    expected_dir = os.path.join(mod_slug, class_slug)
                    expected_path = os.path.join(expected_dir, expected_filename)

                    available_destinations.append({
                        "lesson_id": page_hash,
                        "module_order": mod_order,
                        "module_name": mod_name,
                        "lesson_order": page_order,
                        "lesson_name": page_name,
                        "expected_dir": expected_dir,
                        "expected_path": expected_path,
                        "expected_filename": expected_filename,
                        "label": f"M{mod_order}.{page_order} - {page_name} ({mod_name})"
                    })
    else:
        cache_path = os.path.join(first_folder, "course_structure_cache.json")
        curso = None

        # Try fetching from API if credentials are provided
        if token or auth_session:
            try:
                import requests
                if not auth_session:
                    auth_session = requests.Session()
                    auth_session.headers.update({
                        "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                        "authorization": f"Bearer {token}",
                        "origin": f"https://{subdomain}.club.hotmart.com",
                        "referer": f"https://{subdomain}.club.hotmart.com/",
                        "club": subdomain
                    })

                nav_headers = {
                    "authority": "api-club-course-consumption-gateway-ga.cb.hotmart.com",
                    "accept": "application/json, text/plain, */*",
                    "origin": f"https://{subdomain}.club.hotmart.com",
                    "referer": f"https://{subdomain}.club.hotmart.com/",
                    "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                    "authorization": f"Bearer {token}",
                    "x-product-id": product_id
                }

                print("[INFO] Fetching latest course structure from Hotmart Web API (Ground Truth)...")
                curso = fetch_course_navigation(auth_session, subdomain, nav_headers)
                
                # Cache the fresh structure
                try:
                    with open(cache_path, "w", encoding="utf-8") as f:
                        json.dump(curso, f, indent=2, ensure_ascii=False)
                except Exception:
                    pass
            except Exception as e:
                print(f"[WARN] Live API fetch failed ({e}). Checking local Ground Truth cache...")

        # If live fetch did not return structure, load from cache
        if not curso and os.path.exists(cache_path):
            try:
                with open(cache_path, "r", encoding="utf-8") as f:
                    curso = json.load(f)
                print("[INFO] Loaded course Ground Truth structure from local cache.")
            except Exception:
                pass

        if not curso:
            raise RuntimeError("Could not retrieve course structure from Hotmart API and no valid cache found. Please check your token or connection.")

        modules = curso.get('modules') or curso.get('data') or []
        for idx_mod, mod in enumerate(modules, start=1):
            mod_name = mod.get('name') or f"Modulo_{idx_mod}"
            mod_order = mod.get('moduleOrder') or mod.get('order') or idx_mod
            mod_slug = f"{slugify(str(mod_order))}_{slugify(mod_name)}"
            
            web_modules_list.append({
                "order": mod_order,
                "name": mod_name,
                "slug": mod_slug,
                "clean_slug": clean_slug_name(mod_name)
            })

            if mod_order not in course_structure:
                course_structure[mod_order] = {}
            if mod_name not in course_structure[mod_order]:
                course_structure[mod_order][mod_name] = []
                
            pages = mod.get('pages') or mod.get('lessons') or []
            for idx_page, page in enumerate(pages, start=1):
                page_name = page.get('name') or f"Clase_{idx_page}"
                page_order = page.get('pageOrder') or page.get('order') or idx_page
                page_hash = page.get('hash') or page.get('id')
                
                class_slug = f"{slugify(str(page_order))}.{slugify(page_name)}"
                expected_filename = f"{slugify(str(page_order))}.{slugify(page_name)}.mp4"
                expected_dir = os.path.join(mod_slug, class_slug)
                expected_path = os.path.join(expected_dir, expected_filename)
                
                course_structure[mod_order][mod_name].append([
                    page_order, page_name, page_hash, {"videos": []}, {"anexos": []}, {"links": []},
                    {"has_video_meta": bool(page.get('hasVideo')), "has_attachment_meta": bool(page.get('hasAttachment'))}
                ])
                
                available_destinations.append({
                    "lesson_id": str(page_hash),
                    "module_order": mod_order,
                    "module_name": mod_name,
                    "lesson_order": page_order,
                    "lesson_name": page_name,
                    "expected_dir": expected_dir,
                    "expected_path": expected_path,
                    "expected_filename": expected_filename,
                    "label": f"M{mod_order}.{page_order} - {page_name} ({mod_name})"
                })

    # Load or bootstrap snapshot
    if os.path.exists(snapshot_path):
        try:
            with open(snapshot_path, "r", encoding="utf-8") as f:
                snapshot = json.load(f)
        except Exception:
            snapshot = bootstrap_snapshot(first_folder, course_structure, snapshot_path)
    else:
        snapshot = bootstrap_snapshot(first_folder, course_structure, snapshot_path)

    # Build size-to-snapshot map
    size_to_snapshot = {}
    for l_id, s_info in snapshot.items():
        sz = s_info.get("file_size", 0)
        if sz > 0:
            if sz not in size_to_snapshot:
                size_to_snapshot[sz] = []
            size_to_snapshot[sz].append({
                "lesson_id": l_id,
                "lesson_name": s_info.get("lesson_name", ""),
                "relative_path": s_info.get("relative_path", "")
            })

    # Scan current filesystem for all available MP4 files and index by size
    print(f"[INFO] Scanning filesystem '{first_folder}' to index local video assets...")
    disk_entries = []
    size_to_disk_entries = {}
    for root, _, files in os.walk(first_folder):
        if _is_attachment_video(root):
            continue
        for f in files:
            if f.endswith(".mp4"):
                p = os.path.join(root, f)
                try:
                    sz = os.path.getsize(p)
                    if sz > 0:
                        p_dir = os.path.basename(root)
                        rel_root = os.path.relpath(root, first_folder)
                        rel_parts = rel_root.split(os.sep)
                        parent_mod_dir = rel_parts[0] if len(rel_parts) >= 2 else p_dir
                            
                        entry = {
                            "full_path": p,
                            "rel_path": os.path.relpath(p, first_folder),
                            "file_size": sz,
                            "filename": f,
                            "parent_dir": p_dir,
                            "parent_module_dir": parent_mod_dir,
                            "clean_dir_slug": clean_slug_name(p_dir),
                            "clean_file_slug": clean_slug_name(f),
                            "clean_parent_module_slug": clean_slug_name(parent_mod_dir)
                        }
                        disk_entries.append(entry)
                        size_to_disk_entries.setdefault(sz, []).append(entry)
                except Exception:
                    pass

    actions = {
        "moves": [],       # High-confidence files that need to be renamed/moved to match Web Ground Truth
        "missing": [],     # Web lessons not found anywhere on disk
        "ok": [],          # Correctly positioned and named according to Web Ground Truth
        "orphans": [],     # Disk videos not matched to any lesson (acéfalos o eliminados de la web)
        "available_destinations": available_destinations
    }

    used_disk_paths = set()

    print("\nAuditing files against Web Ground Truth with Size-First & Semantic Verification...")
    print("=" * 80)

    # Main evaluation loop: iterate over Web Ground Truth
    for mod_order in sorted(course_structure.keys()):
        for mod_name, lessons in course_structure[mod_order].items():
            mod_slug = f"{slugify(str(mod_order))}_{slugify(mod_name)}"
            clean_mod_slug = clean_slug_name(mod_name)
            
            for lesson in lessons:
                lesson_order = lesson[0]
                lesson_name = lesson[1]
                lesson_id = str(lesson[2])
                clean_target = clean_slug_name(lesson_name)
                
                # STRICT Web Ground Truth expected names and paths
                class_slug = f"{slugify(str(lesson_order))}.{slugify(lesson_name)}"
                expected_filename = f"{slugify(str(lesson_order))}.{slugify(lesson_name)}.mp4"
                expected_dir = os.path.join(first_folder, mod_slug, class_slug)
                expected_file_path = os.path.join(expected_dir, expected_filename)

                # Several videos in the lesson folder stay as separate files.
                # One video that is not the lesson filename is still renamed.
                part_paths = list_multipart_videos(expected_dir, expected_filename)
                canonical_ready = (
                    os.path.isfile(expected_file_path) and os.path.getsize(expected_file_path) > 0
                )
                if len(part_paths) >= 2 and not canonical_ready:
                    for part_path in part_paths:
                        used_disk_paths.add(part_path)
                    snapshot[lesson_id] = {
                        "lesson_name": lesson_name,
                        "file_size": os.path.getsize(part_paths[0]),
                        "relative_path": os.path.relpath(part_paths[0], first_folder),
                        "part_paths": [os.path.relpath(p, first_folder) for p in part_paths]
                    }
                    actions["ok"].append({
                        "lesson_id": lesson_id,
                        "name": lesson_name,
                        "path": os.path.relpath(part_paths[0], first_folder)
                    })
                    continue
                if part_paths and canonical_ready:
                    for part_path in part_paths:
                        used_disk_paths.add(part_path)
                
                # -------------------------------------------------------------
                # 1. DIRECT LOCATION CHECK: Already in exact expected Web path?
                # -------------------------------------------------------------
                if os.path.exists(expected_file_path) and os.path.getsize(expected_file_path) > 0:
                    size = os.path.getsize(expected_file_path)
                    snapshot[lesson_id] = {
                        "lesson_name": lesson_name,
                        "file_size": size,
                        "relative_path": os.path.relpath(expected_file_path, first_folder)
                    }
                    used_disk_paths.add(expected_file_path)
                    actions["ok"].append({
                        "lesson_id": lesson_id,
                        "name": lesson_name,
                        "path": os.path.relpath(expected_file_path, first_folder)
                    })
                    continue

                matched_entry = None
                match_confidence = 0.0

                # -------------------------------------------------------------
                # 2. PRIMARY FILTER: FILE SIZE MATCHING (Size-First)
                # -------------------------------------------------------------
                if lesson_id in snapshot:
                    rec_sz = snapshot[lesson_id].get("file_size", 0)
                    rec_rel = snapshot[lesson_id].get("relative_path", "")
                    
                    if rec_sz > 0:
                        # Find disk files with exact matching file size that are not yet assigned
                        size_candidates = [
                            e for e in size_to_disk_entries.get(rec_sz, [])
                            if e["full_path"] not in used_disk_paths
                        ]
                        
                        if size_candidates:
                            # Prioritize exact previous snapshot path if present on disk
                            for cand in size_candidates:
                                if cand["rel_path"] == rec_rel:
                                    matched_entry = cand
                                    match_confidence = 1.0
                                    break
                            
                            # If not matching the previous path, rank candidates by semantic similarity
                            if not matched_entry:
                                best_cand = None
                                best_cand_score = -1.0
                                
                                for cand in size_candidates:
                                    n_sim = max(
                                        calculate_regex_similarity(cand["clean_dir_slug"], clean_target),
                                        calculate_regex_similarity(cand["clean_file_slug"], clean_target)
                                    )
                                    m_sim = calculate_regex_similarity(cand["clean_parent_module_slug"], clean_mod_slug)
                                    score = (n_sim * 0.7) + (m_sim * 0.3)
                                    if score > best_cand_score:
                                        best_cand_score = score
                                        best_cand = cand
                                
                                # If file size is completely unique on disk (99.6% fingerprint)
                                if len(size_candidates) == 1:
                                    matched_entry = best_cand
                                    match_confidence = 0.98 if best_cand_score >= 0.20 else 0.88
                                elif best_cand and best_cand_score >= 0.30:
                                    matched_entry = best_cand
                                    match_confidence = 0.85 + (best_cand_score * 0.15)

                # -------------------------------------------------------------
                # 3. SECONDARY / MODULE-SCOPED FALLBACK (No snapshot size match)
                # -------------------------------------------------------------
                # Strictly scoped to candidates whose parent module matches
                # to prevent common names like "1. Introducción" jumping modules.
                if not matched_entry:
                    best_mod_cand = None
                    best_mod_score = 0.0
                    
                    for entry in disk_entries:
                        if entry["full_path"] in used_disk_paths:
                            continue
                            
                        mod_sim = calculate_regex_similarity(entry["clean_parent_module_slug"], clean_mod_slug)
                        # Require high parent module similarity
                        if mod_sim >= 0.70:
                            name_sim = max(
                                calculate_regex_similarity(entry["clean_dir_slug"], clean_target),
                                calculate_regex_similarity(entry["clean_file_slug"], clean_target)
                            )
                            # Require strong lesson name match
                            if name_sim >= 0.75:
                                total_score = (mod_sim * 0.4) + (name_sim * 0.6)
                                if total_score > best_mod_score:
                                    best_mod_score = total_score
                                    best_mod_cand = entry
                    
                    if best_mod_cand and best_mod_score >= 0.75:
                        matched_entry = best_mod_cand
                        match_confidence = best_mod_score

                # -------------------------------------------------------------
                # Process results for this Web lesson
                # -------------------------------------------------------------
                if matched_entry:
                    parent = os.path.dirname(matched_entry["full_path"])
                    parent_name = os.path.basename(parent)
                    same_lesson_folder = (
                        os.path.abspath(parent) == os.path.abspath(expected_dir)
                        or (clean_target and clean_slug_name(parent_name) == clean_target)
                    )
                    sibling_paths = [
                        entry["full_path"]
                        for entry in disk_entries
                        if os.path.dirname(entry["full_path"]) == parent
                    ]
                    # A split lesson stores every part in one lesson folder.
                    # Claim them together so the extra parts are not orphans.
                    if same_lesson_folder and len(sibling_paths) > 1:
                        used_disk_paths.update(sibling_paths)
                    else:
                        used_disk_paths.add(matched_entry["full_path"])
                    actions["moves"].append({
                        "lesson_id": lesson_id,
                        "name": lesson_name,
                        "module_name": mod_name,
                        "confidence": int(match_confidence * 100),
                        "current_path": matched_entry["rel_path"],
                        "current_dir": os.path.relpath(os.path.dirname(matched_entry["full_path"]), first_folder),
                        "expected_path": os.path.relpath(expected_file_path, first_folder),
                        "expected_dir": os.path.relpath(expected_dir, first_folder),
                        "expected_filename": expected_filename,
                        "file_size": matched_entry["file_size"]
                    })
                else:
                    actions["missing"].append({
                        "lesson_id": lesson_id,
                        "module_name": mod_name,
                        "name": lesson_name,
                        "expected_path": os.path.relpath(expected_file_path, first_folder),
                        "expected_dir": os.path.relpath(expected_dir, first_folder),
                        "expected_filename": expected_filename
                    })

    # -------------------------------------------------------------------------
    # 4. ORPHANS: Videos on disk not matched to any active Web lesson
    # -------------------------------------------------------------------------
    for entry in disk_entries:
        if entry["full_path"] not in used_disk_paths:
            orphan_name = entry["clean_file_slug"] or entry["clean_dir_slug"]
            parent_mod = entry["parent_module_dir"]
            clean_parent = entry["clean_parent_module_slug"]
            
            # Find best matching Web Module for this parent directory
            best_mod_match = None
            best_mod_score = 0.0
            for wmod in web_modules_list:
                m_score = calculate_regex_similarity(clean_parent, wmod["clean_slug"])
                if m_score > best_mod_score:
                    best_mod_score = m_score
                    best_mod_match = wmod

            # Check if file size matches any snapshot record
            size_matches = size_to_snapshot.get(entry["file_size"], [])
            size_matched_lesson = size_matches[0] if size_matches else None

            # Compute regex & parent similarity rankings against missing/available lessons
            suggestions = []
            for dest in available_destinations:
                score_name = calculate_regex_similarity(orphan_name, dest["lesson_name"])
                score_dir = calculate_regex_similarity(entry["clean_dir_slug"], dest["lesson_name"])
                base_score = max(score_name, score_dir)
                
                # Bonus if lesson belongs to the matching parent module
                if best_mod_match and dest["module_order"] == best_mod_match["order"]:
                    mod_boost = 0.25 * best_mod_score
                    total_score = min(1.0, base_score + mod_boost)
                else:
                    total_score = base_score

                # Bonus if size matches
                if size_matched_lesson and str(dest["lesson_id"]) == str(size_matched_lesson["lesson_id"]):
                    total_score = max(total_score, 0.95)

                if total_score >= 0.30:
                    suggestions.append({
                        "lesson_id": dest["lesson_id"],
                        "lesson_name": dest["lesson_name"],
                        "module_name": dest["module_name"],
                        "expected_dir": dest["expected_dir"],
                        "expected_path": dest["expected_path"],
                        "expected_filename": dest["expected_filename"],
                        "confidence": int(total_score * 100),
                        "parent_module_matched": bool(best_mod_match and dest["module_order"] == best_mod_match["order"])
                    })
            
            suggestions.sort(key=lambda s: s["confidence"], reverse=True)
            top_sug = suggestions[0] if suggestions else None
            
            actions["orphans"].append({
                "file_path": entry["rel_path"],
                "filename": entry["filename"],
                "current_dir": os.path.relpath(os.path.dirname(entry["full_path"]), first_folder),
                "parent_module_dir": parent_mod,
                "file_size": entry["file_size"],
                "clean_slug": orphan_name,
                "suggested_lesson_id": top_sug["lesson_id"] if top_sug else None,
                "suggested_lesson_name": top_sug["lesson_name"] if top_sug else None,
                "suggested_expected_dir": top_sug["expected_dir"] if top_sug else None,
                "suggested_expected_filename": top_sug["expected_filename"] if top_sug else None,
                "confidence": top_sug["confidence"] if top_sug else 0,
                "size_matched_lesson_name": size_matched_lesson["lesson_name"] if size_matched_lesson else None,
                "parent_suggested_module": best_mod_match["name"] if (best_mod_match and best_mod_score >= 0.50) else None,
                "parent_suggested_score": int(best_mod_score * 100) if best_mod_match else 0,
                "suggestions": suggestions[:8]
            })

    # Save active snapshot updates
    with open(snapshot_path, "w", encoding="utf-8") as f:
        json.dump(snapshot, f, indent=2, ensure_ascii=False)

    # Save action plans
    with open(actions_path, "w", encoding="utf-8") as f:
        json.dump(actions, f, indent=2, ensure_ascii=False)

    # Report results
    print("=" * 80)
    print("SYNC AUDIT REPORT SUMMARY (Hotmart Web Ground Truth):")
    print(f"  🟢 OK (In Expected Location)  : {len(actions['ok'])}")
    print(f"  🟡 Auto Moves (Found in Disk) : {len(actions['moves'])}")
    print(f"  🟣 Orphans (Videos Acéfalos)  : {len(actions['orphans'])}")
    print(f"  🔴 Missing (Needs Download)   : {len(actions['missing'])}")
    print("=" * 80)

    return actions


def check_sync():
    """CLI entrypoint."""
    try:
        actions = run_sync_audit()
        print(f"\n[SUCCESS] Audit complete. Found {len(actions['moves'])} moves, {len(actions['orphans'])} orphans.")
    except Exception as e:
        print(f"[ERROR] Sync audit failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    check_sync()
