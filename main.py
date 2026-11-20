import os
import sys
import importlib.util

backend_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "backend")
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

spec = importlib.util.spec_from_file_location("main", os.path.join(backend_dir, "main.py"))
_mod = importlib.util.module_from_spec(spec)
sys.modules["main"] = _mod
spec.loader.exec_module(_mod)

# Export all symbols including app
for attr in dir(_mod):
    if not attr.startswith("__"):
        globals()[attr] = getattr(_mod, attr)

app = getattr(_mod, "app", None)

if __name__ == "__main__":
    os.chdir(backend_dir)
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
