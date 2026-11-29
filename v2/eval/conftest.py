"""pytest bootstrap: make v2/eval importable as the top-level for gen/score/etc."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
