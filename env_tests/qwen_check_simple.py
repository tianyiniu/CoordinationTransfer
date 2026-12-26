"""One short call with and one without reasoning. --model 4b, 9b or 27b.

python env_tests/qwen_check_simple.py --model 9b
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import env_check  # noqa: E402

env_check.simple("qwen")
