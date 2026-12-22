"""Single Vercel Flask entrypoint; the application lives in scholarai/."""
import sys
from pathlib import Path

SCHOLARAI_ROOT = Path(__file__).resolve().parent / "scholarai"
if str(SCHOLARAI_ROOT) not in sys.path:
    sys.path.insert(0, str(SCHOLARAI_ROOT))

from app import create_app

app = create_app()
