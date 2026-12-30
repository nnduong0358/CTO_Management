"""Stage only the application modules that Cloudflare should upload."""
from pathlib import Path
from shutil import copyfile

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / ".wrangler" / "cto-worker"
MODULES = ("__init__.py", "api.py", "cloud_store.py", "domain.py", "reports.py", "store.py")

if __name__ == "__main__":
    package = TARGET / "cto"
    package.mkdir(parents=True, exist_ok=True)
    copyfile(ROOT / "worker.py", TARGET / "worker.py")
    for module in MODULES:
        copyfile(ROOT / "cto" / module, package / module)
