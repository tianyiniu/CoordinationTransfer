"""One short call with and one without reasoning. --model 20b or 120b.

python env_tests/gpt_check_simple.py --model 120b
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import env_check  # noqa: E402

env_check.simple("gpt")
