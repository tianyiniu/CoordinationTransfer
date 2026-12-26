"""One episode of each task. --model e2b, 12b or 31b.

python env_tests/gemma_check_tasks.py --model 12b
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import env_check  # noqa: E402

env_check.tasks("gemma")
