import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCHOLARAI_ROOT = PROJECT_ROOT / "scholarai"
if str(SCHOLARAI_ROOT) not in sys.path:
    sys.path.insert(0, str(SCHOLARAI_ROOT))

from app import create_app

app = create_app()
