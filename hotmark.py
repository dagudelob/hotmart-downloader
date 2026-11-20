import os
import sys
import importlib.util

backend_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "backend")
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

spec = importlib.util.spec_from_file_location("hotmark", os.path.join(backend_dir, "hotmark.py"))
_mod = importlib.util.module_from_spec(spec)
sys.modules["hotmark"] = _mod
spec.loader.exec_module(_mod)

# Export all symbols
for attr in dir(_mod):
    if not attr.startswith("__"):
        globals()[attr] = getattr(_mod, attr)

if __name__ == "__main__":
    os.chdir(backend_dir)
    _mod.listacursos(*_mod.autenticacao())
