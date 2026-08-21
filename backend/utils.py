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


