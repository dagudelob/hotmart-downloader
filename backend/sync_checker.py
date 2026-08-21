import os
import sys
import glob
import json
from dotenv import load_dotenv

# Ensure we can import from local files
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from utils import (
    slugify, clean_slug_name, get_env_file_path, resolve_course_folder,
    calculate_regex_similarity
)
from hotmark import fetch_course_navigation

load_dotenv(dotenv_path=get_env_file_path())


def bootstrap_snapshot(first_folder, course_structure, snapshot_path):
    """
    Initializes the snapshot file mapping lesson_id to file_size and path
    by scanning the disk for matching files.
    """
    print("[INFO] Bootstrapping local download snapshot from existing disk files...")
    snapshot = {}
    
    # Cache all .mp4 files on disk with their sizes
    disk_files = []
    for root, dirs, files in os.walk(first_folder):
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
                # Direct folder check
                if os.path.exists(expected_dir):
                    mp4s = glob.glob(os.path.join(expected_dir, "*.mp4"))
                    if mp4s:
                        found_path = mp4s[0]
                
                # Check candidate names anywhere on disk matching clean lesson slug
                if not found_path:
                    target_clean = clean_slug_name(lesson_name)
                    for (p, sz, p_dir, f_name) in disk_files:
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
    Incorporates:
    1. Parent Module Folder (Carpeta Padre) correlation.
    2. Exact File Size matching against Snapshot & Historical data.
    3. Regex Title & Token Sequence similarity scoring.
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
        # Fetch latest structure from API (Ground Truth)
        if not token and not auth_session:
            raise ValueError("TOKEN must be provided or set in .env")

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

    # Build size-to-snapshot map for fast size correlation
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

    # Scan current filesystem for all available MP4 files and parent folders
    print(f"[INFO] Scanning filesystem '{first_folder}' to index local video assets...")
    disk_entries = []
    for root, dirs, files in os.walk(first_folder):
        for f in files:
            if f.endswith(".mp4"):
                p = os.path.join(root, f)
                try:
                    sz = os.path.getsize(p)
                    if sz > 0:
                        p_dir = os.path.basename(root)
                        
                        # Determine parent module folder (1 level above lesson dir)
                        rel_root = os.path.relpath(root, first_folder)
                        rel_parts = rel_root.split(os.sep)
                        if len(rel_parts) >= 2:
                            parent_mod_dir = rel_parts[0]
                        else:
                            parent_mod_dir = p_dir
                            
                        disk_entries.append({
                            "full_path": p,
                            "rel_path": os.path.relpath(p, first_folder),
                            "file_size": sz,
                            "filename": f,
                            "parent_dir": p_dir,
                            "parent_module_dir": parent_mod_dir,
                            "clean_dir_slug": clean_slug_name(p_dir),
                            "clean_file_slug": clean_slug_name(f),
                            "clean_parent_module_slug": clean_slug_name(parent_mod_dir)
                        })
                except Exception:
                    pass

    actions = {
        "moves": [],       # High-confidence files that need to be renamed/moved
        "missing": [],     # Web lessons not found anywhere on disk
        "ok": [],          # Correctly positioned
        "orphans": [],     # Disk videos not matched to any lesson (acéfalos)
        "available_destinations": available_destinations
    }

    used_disk_paths = set()

    print("\nAuditing files against Web Ground Truth with Parent Module & Size Correlation...")
    print("=" * 80)

    for mod_order in sorted(course_structure.keys()):
        for mod_name, lessons in course_structure[mod_order].items():
            mod_slug = f"{slugify(str(mod_order))}_{slugify(mod_name)}"
            clean_mod_slug = clean_slug_name(mod_name)
            
            for lesson in lessons:
                lesson_order = lesson[0]
                lesson_name = lesson[1]
                lesson_id = str(lesson[2])
                clean_target = clean_slug_name(lesson_name)
                
                class_slug = f"{slugify(str(lesson_order))}.{slugify(lesson_name)}"
                expected_filename = f"{slugify(str(lesson_order))}.{slugify(lesson_name)}.mp4"
                expected_dir = os.path.join(first_folder, mod_slug, class_slug)
                expected_file_path = os.path.join(expected_dir, expected_filename)
                
                # 1. Check if file is already correctly placed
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

                # 2. Match lesson across disk with multi-factor strategies
                matched_entry = None
                match_confidence = 0.0
                
                # Strategy A: Snapshot recorded path
                if lesson_id in snapshot:
                    prev_rel = snapshot[lesson_id].get("relative_path", "")
                    prev_full = os.path.join(first_folder, prev_rel)
                    if prev_full not in used_disk_paths and os.path.exists(prev_full) and os.path.getsize(prev_full) > 0:
                        for entry in disk_entries:
                            if entry["full_path"] == prev_full:
                                matched_entry = entry
                                match_confidence = 1.0
                                break

                # Strategy B: Exact Clean Slug Match (dir or file)
                if not matched_entry and clean_target:
                    for entry in disk_entries:
                        if entry["full_path"] in used_disk_paths:
                            continue
                        if clean_target == entry["clean_dir_slug"] or clean_target == entry["clean_file_slug"]:
                            matched_entry = entry
                            match_confidence = 1.0
                            break

                # Strategy C: Parent Module Correlation + Class Title/Order Match
                if not matched_entry:
                    best_score = 0.0
                    best_cand = None
                    for entry in disk_entries:
                        if entry["full_path"] in used_disk_paths:
                            continue
                            
                        # Parent module similarity
                        mod_sim = calculate_regex_similarity(entry["clean_parent_module_slug"], clean_mod_slug)
                        # Lesson name similarity
                        name_sim_dir = calculate_regex_similarity(entry["clean_dir_slug"], clean_target)
                        name_sim_file = calculate_regex_similarity(entry["clean_file_slug"], clean_target)
                        name_sim = max(name_sim_dir, name_sim_file)
                        
                        # If parent module matches, lower threshold for lesson match
                        if mod_sim >= 0.75:
                            combined_score = 0.4 * mod_sim + 0.6 * name_sim
                            # If class order number matches in filename/folder
                            if entry["clean_dir_slug"].startswith(str(lesson_order)) or entry["filename"].startswith(f"{lesson_order}."):
                                combined_score = max(combined_score, 0.88)
                        else:
                            combined_score = name_sim

                        if combined_score > best_score:
                            best_score = combined_score
                            best_cand = entry
                    
                    if best_score >= 0.75 and best_cand:
                        matched_entry = best_cand
                        match_confidence = best_score

                # Strategy D: Recorded File Size Match from snapshot
                if not matched_entry and lesson_id in snapshot:
                    recorded_sz = snapshot[lesson_id].get("file_size", 0)
                    if recorded_sz > 0:
                        for entry in disk_entries:
                            if entry["full_path"] not in used_disk_paths and entry["file_size"] == recorded_sz:
                                matched_entry = entry
                                match_confidence = 0.85
                                break

                # Process results for this lesson
                if matched_entry:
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

    # Find orphan videos (acéfalos) on disk and enrich with Parent Folder & File Size analysis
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

            # Compute regex & parent similarity rankings against all missing/available lessons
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
