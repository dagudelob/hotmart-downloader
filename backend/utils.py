import os
import re
import unicodedata

def slugify(value, allow_unicode=False):
    """
    Converts string to a clean slug format for valid file and directory names.
    Taken from Django text utilities.
    """
    value = str(value)
    if allow_unicode:
        value = unicodedata.normalize('NFKC', value)
    else:
        value = unicodedata.normalize('NFKD', value).encode('ascii', 'ignore').decode('ascii')
    value = re.sub(r'[^\w\s-]', '', value.lower())
    return re.sub(r'[-\s]+', '-', value).strip('-_')

_GENERIC_MEDIA_SLUGS = {"video", "aula", "clase", "lesson", "media"}
_PART_ONLY_SLUG = re.compile(r"(?:parte|part|pt)-?\d+")


def _media_title_slug(media_name, order):
    """
    Slug of a Hotmart media title, using the same cleanup as lesson names.
    Drops a trailing video extension and a leading copy of the lesson order
    ("2. Title.mp4" -> "title").
    """
    title = str(media_name or "").strip()
    title = re.sub(r"\.(mp4|m4v|mov|mkv|webm)$", "", title, flags=re.IGNORECASE).strip()
    order_text = str(order).strip()
    if order_text:
        title = re.sub(rf"^{re.escape(order_text)}\s*[\.\-_:]\s*", "", title).strip()
    name_slug = slugify(title)
    # "pt 1.mp4" slugifies to "pt-1mp4" once the dot is removed. Drop that leftover.
    name_slug = re.sub(r"(\d)mp4$", r"\1", name_slug)
    return name_slug


def lesson_video_filename(order, lesson_name, index=1, total=1, media_name=""):
    """
    Filename for one video that belongs to a lesson.

    Same pattern as the rest of the project: `{order}.{slug}.mp4`.
    One video uses the lesson title. Several videos use each media title,
    for example `2.como-treinar-as-musicas-pt-1.mp4`.
    """
    order_slug = slugify(order)
    lesson_slug = slugify(lesson_name)
    if total <= 1:
        slug = lesson_slug or "video"
        return f"{order_slug}.{slug}.mp4" if order_slug else f"{slug}.mp4"

    name_slug = _media_title_slug(media_name, order)
    if (
        not name_slug
        or name_slug in _GENERIC_MEDIA_SLUGS
        or name_slug == lesson_slug
        or _PART_ONLY_SLUG.fullmatch(name_slug)
    ):
        name_slug = f"{lesson_slug}-pt-{int(index)}" if lesson_slug else f"pt-{int(index)}"
    if order_slug:
        return f"{order_slug}.{name_slug}.mp4"
    return f"{name_slug}.mp4"


def list_multipart_videos(directory, lesson_filename):
    """Other non-empty videos already stored beside the single-video filename."""
    canonical = os.path.basename(str(lesson_filename))
    if not directory or not os.path.isdir(directory):
        return []
    found = []
    for name in os.listdir(directory):
        if not name.endswith(".mp4") or name == canonical:
            continue
        path = os.path.join(directory, name)
        try:
            if os.path.getsize(path) > 0:
                found.append(path)
        except OSError:
            continue
    return sorted(found)


def get_env_file_path() -> str:
    """
    Determines absolute path to project .env file reliably,
    regardless of current working directory.
    """
    backend_dir = os.path.dirname(os.path.abspath(__file__))
    repo_root = os.path.dirname(backend_dir)
    root_env = os.path.join(repo_root, ".env")
    backend_env = os.path.join(backend_dir, ".env")
    
    if os.path.exists(root_env):
        return root_env
    if os.path.exists(backend_env):
        return backend_env
    if os.path.exists(".env"):
        return os.path.abspath(".env")
    return root_env

def clean_slug_name(value: str) -> str:
    """
    Strips leading module/lesson order numbers (e.g. '1.', '16_', '01-')
    and returns clean base slug for fuzzy/cross-module matching.
    """
    raw_slug = slugify(value)
    # Remove leading numbers and separators like 1-, 16-, 1_, 1.
    cleaned = re.sub(r'^[0-9]+[-_.]*', '', raw_slug)
    return cleaned.strip('-_')

def resolve_course_folder(subdomain: str, download_dir: str = "") -> str:
    """
    Resolves the exact course root directory on disk based on subdomain and download_dir.
    Checks existing folders before falling back to default.
    """
    sub_clean = subdomain.strip()
    candidate_names = [
        f"universo-hot-{sub_clean}",
        sub_clean,
    ]
    base_dirs = [download_dir] if download_dir else ["."]
    
    for base in base_dirs:
        for c_name in candidate_names:
            p = os.path.join(base, c_name)
            if os.path.exists(p) and os.path.isdir(p):
                return os.path.abspath(p)
                
    def_name = candidate_names[0]
    return os.path.abspath(os.path.join(download_dir, def_name) if download_dir else def_name)

STOP_WORDS = {
    "de", "la", "el", "los", "las", "en", "con", "para", "por", "un", "una",
    "y", "o", "a", "the", "of", "to", "in", "and", "part", "parte", "aula",
    "clase", "video", "modulo", "module", "lesson", "capitulo", "seccion"
}

def extract_search_tokens(text: str) -> list:
    """Extracts normalized, non-stopword alphanumeric tokens from a name/path."""
    clean = clean_slug_name(text)
    tokens = [t for t in clean.split("-") if t and len(t) > 1 and t not in STOP_WORDS]
    return tokens

def calculate_regex_similarity(source_name: str, target_name: str) -> float:
    """
    Computes a regex-driven similarity score (0.0 to 1.0) between two lesson names,
    detecting subtle alterations, reordering, abbreviations, and prefix/suffix changes.
    """
    src_tokens = extract_search_tokens(source_name)
    tgt_tokens = extract_search_tokens(target_name)

    if not src_tokens or not tgt_tokens:
        return 0.0

    src_str = "-".join(src_tokens)
    tgt_str = "-".join(tgt_tokens)

    # 1. Exact token match
    if src_str == tgt_str:
        return 1.0

    # 2. Strict sequential regex pattern match (e.g. word1.*word2.*word3)
    try:
        pattern = ".*".join([re.escape(t) for t in src_tokens if len(t) >= 3])
        if pattern and re.search(pattern, tgt_str):
            return 0.95
    except Exception:
        pass

    try:
        reverse_pattern = ".*".join([re.escape(t) for t in tgt_tokens if len(t) >= 3])
        if reverse_pattern and re.search(reverse_pattern, src_str):
            return 0.90
    except Exception:
        pass

    # 3. Token set Jaccard overlap
    set_src = set(src_tokens)
    set_tgt = set(tgt_tokens)
    intersection = set_src.intersection(set_tgt)
    union = set_src.union(set_tgt)
    jaccard = len(intersection) / len(union) if union else 0.0

    # 4. Partial substring token matches (e.g. "producto" vs "productos", "creacion" vs "crear")
    partial_matches = 0
    for s in set_src:
        for t in set_tgt:
            if s != t and (s.startswith(t) or t.startswith(s) or (len(s) >= 4 and len(t) >= 4 and s[:4] == t[:4])):
                partial_matches += 1
                break
    
    partial_bonus = (partial_matches / max(len(set_src), 1)) * 0.25
    final_score = min(1.0, jaccard + partial_bonus)

    # 5. Substring containment bonus
    if src_str in tgt_str or tgt_str in src_str:
        final_score = max(final_score, 0.85)

    return round(final_score, 2)


