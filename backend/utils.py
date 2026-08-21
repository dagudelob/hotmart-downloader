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
