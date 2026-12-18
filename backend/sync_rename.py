import os
import sys
import json
import shutil

# Ensure we can import from local files
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from utils import get_env_file_path, resolve_course_folder


def _same_path(left, right):
    if not left or not right:
        return False
    return os.path.abspath(left) == os.path.abspath(right)


def _kept_video_path(directory, expected_filename):
    """Video that should represent the lesson after a move."""
    if not directory or not os.path.isdir(directory):
        return ""
    canonical = os.path.join(directory, expected_filename) if expected_filename else ""
    try:
        if canonical and os.path.isfile(canonical) and os.path.getsize(canonical) > 0:
            return canonical
    except OSError:
        pass
    parts = []
    for name in os.listdir(directory):
        if not name.endswith(".mp4"):
            continue
        path = os.path.join(directory, name)
        try:
            if os.path.isfile(path) and os.path.getsize(path) > 0:
                parts.append(path)
        except OSError:
            continue
    return sorted(parts)[0] if parts else ""


def clean_empty_directories(path, base_limit):
    """Recursively removes empty directories up to the base limit."""
    if not os.path.exists(path) or not os.path.isdir(path):
        return
    if os.path.abspath(path) == os.path.abspath(base_limit):
        return
        
    try:
        if not os.listdir(path):
            os.rmdir(path)
            print(f"  [CLEANUP] Removed empty directory: {os.path.relpath(path, base_limit)}")
            parent = os.path.dirname(path)
            clean_empty_directories(parent, base_limit)
    except Exception as e:
        print(f"  [WARNING] Failed to remove directory {path}: {e}")


def run_rename(custom_moves=None):
    from dotenv import load_dotenv
    load_dotenv(dotenv_path=get_env_file_path())
    
    subdomain = os.getenv("SUBDOMAIN", "").strip()
    download_dir = os.getenv("DOWNLOAD_DIR", "").strip()

    if not subdomain:
        print("[ERROR] SUBDOMAIN must be set in .env")
        sys.exit(1)

    first_folder = resolve_course_folder(subdomain, download_dir)

    if not os.path.exists(first_folder):
        print(f"[ERROR] Target folder '{first_folder}' does not exist.")
        sys.exit(1)

    actions_path = os.path.join(first_folder, "sync_actions.json")
    snapshot_path = os.path.join(first_folder, "download_snapshot.json")

    moves = []
    if custom_moves is not None:
        moves = custom_moves
    else:
        if not os.path.exists(actions_path):
            print("[ERROR] No sync action plan found. Please run 'Audit Disk vs Web' first.")
            sys.exit(1)

        try:
            with open(actions_path, "r", encoding="utf-8") as f:
                actions = json.load(f)
            moves = actions.get("moves", [])
        except Exception as e:
            print(f"[ERROR] Could not load action plan: {e}")
            sys.exit(1)

    if not moves:
        print("[INFO] No pending move actions to execute.")
        try:
            if os.path.exists(actions_path):
                os.remove(actions_path)
        except Exception:
            pass
        return {"status": "success", "moved_count": 0}

    # Load snapshot to update it
    snapshot = {}
    if os.path.exists(snapshot_path):
        try:
            with open(snapshot_path, "r", encoding="utf-8") as f:
                snapshot = json.load(f)
        except Exception:
            pass

    print(f"[INFO] Commencing reorganization of {len(moves)} items based on Hotmart Web layout...")
    print("=" * 80)

    successful_moves = 0
    directories_to_clean = set()

    for idx, move in enumerate(moves, 1):
        curr_rel = move.get("current_path") or move.get("file_path", "")
        exp_rel = move.get("expected_path") or ""
        curr_dir_rel = move.get("current_dir") or os.path.dirname(curr_rel)
        exp_dir_rel = move.get("expected_dir") or os.path.dirname(exp_rel)
        expected_filename = move.get("expected_filename") or (os.path.basename(exp_rel) if exp_rel else "")
        lesson_id = str(move.get("lesson_id", ""))
        name = move.get("name") or move.get("lesson_name") or expected_filename

        curr_full = os.path.join(first_folder, curr_rel) if curr_rel else ""
        exp_full = os.path.join(first_folder, exp_rel) if exp_rel else ""
        curr_dir_full = os.path.join(first_folder, curr_dir_rel) if curr_dir_rel else ""
        exp_dir_full = os.path.join(first_folder, exp_dir_rel) if exp_dir_rel else ""

        if not os.path.exists(curr_full) and not os.path.exists(curr_dir_full):
            print(f"  [SKIP] Source not found: {curr_rel or curr_dir_rel}")
            continue

        if not exp_dir_full:
            print(f"  [SKIP] No target directory specified for: {name}")
            continue

        # Create expected destination directory
        os.makedirs(exp_dir_full, exist_ok=True)

        print(f"  [{idx}/{len(moves)}] Moving files for: '{name}'")
        print(f"       From: {curr_dir_rel or curr_rel}")
        print(f"       To  : {exp_dir_rel}")

        try:
            # If moving an entire folder
            if os.path.exists(curr_dir_full) and os.path.isdir(curr_dir_full):
                dir_entries = os.listdir(curr_dir_full)
                mp4_count = sum(1 for item in dir_entries if item.endswith(".mp4"))
                same_dir = _same_path(curr_dir_full, exp_dir_full)
                for item in dir_entries:
                    src_item = os.path.join(curr_dir_full, item)
                    
                    # One video takes the lesson filename. Several videos keep
                    # their own {order}.{slug}.mp4 names.
                    if item.endswith(".mp4"):
                        if mp4_count > 1:
                            target_file_name = item
                        else:
                            target_file_name = expected_filename if expected_filename else item
                        dst_item = os.path.join(exp_dir_full, target_file_name)
                    elif item == "Materials" and os.path.isdir(src_item):
                        dst_item = os.path.join(exp_dir_full, "Materials")
                        if _same_path(src_item, dst_item):
                            continue
                        if os.path.exists(dst_item):
                            for file_in_mat in os.listdir(src_item):
                                mat_src = os.path.join(src_item, file_in_mat)
                                mat_dst = os.path.join(dst_item, file_in_mat)
                                if _same_path(mat_src, mat_dst):
                                    continue
                                shutil.move(mat_src, mat_dst)
                            os.rmdir(src_item)
                            continue
                    else:
                        dst_item = os.path.join(exp_dir_full, item)

                    if _same_path(src_item, dst_item):
                        continue
                    shutil.move(src_item, dst_item)

                if not same_dir:
                    directories_to_clean.add(curr_dir_full)
                    parent_old_mod = os.path.dirname(curr_dir_full)
                    directories_to_clean.add(parent_old_mod)
            elif os.path.exists(curr_full):
                current_name = os.path.basename(curr_full)
                target_file_name = expected_filename if expected_filename else current_name
                dst_file_full = os.path.join(exp_dir_full, target_file_name)
                if not _same_path(curr_full, dst_file_full):
                    shutil.move(curr_full, dst_file_full)
                parent_dir = os.path.dirname(curr_full)
                if not _same_path(parent_dir, exp_dir_full):
                    directories_to_clean.add(parent_dir)

            # Point the snapshot at a video that is actually on disk.
            # Split lessons keep their part names, so the single-video path may be absent.
            target_check = _kept_video_path(exp_dir_full, expected_filename)
            if lesson_id and target_check:
                record = {
                    "lesson_name": name,
                    "file_size": os.path.getsize(target_check),
                    "relative_path": os.path.relpath(target_check, first_folder)
                }
                part_rels = []
                for part_name in sorted(os.listdir(exp_dir_full)):
                    if not part_name.endswith(".mp4"):
                        continue
                    part_full = os.path.join(exp_dir_full, part_name)
                    try:
                        if os.path.isfile(part_full) and os.path.getsize(part_full) > 0:
                            part_rels.append(os.path.relpath(part_full, first_folder))
                    except OSError:
                        continue
                if len(part_rels) > 1:
                    record["part_paths"] = part_rels
                snapshot[lesson_id] = record

            successful_moves += 1
        except Exception as e:
            print(f"    [ERROR] Failed to move '{name}': {e}")

    # Save updated snapshot
    with open(snapshot_path, "w", encoding="utf-8") as f:
        json.dump(snapshot, f, indent=2, ensure_ascii=False)

    # Clean up empty parent directories
    print("\nCleaning up empty directories...")
    print("-" * 50)
    for d in sorted(directories_to_clean, key=len, reverse=True):
        clean_empty_directories(d, first_folder)

    # Delete action plan
    try:
        if os.path.exists(actions_path):
            os.remove(actions_path)
    except Exception:
        pass

    print("=" * 80)
    print(f"[SUCCESS] Reorganization complete! {successful_moves} of {len(moves)} items updated.")
    return {"status": "success", "moved_count": successful_moves}

if __name__ == "__main__":
    run_rename()
