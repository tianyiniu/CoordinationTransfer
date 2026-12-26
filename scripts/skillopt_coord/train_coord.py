"""Run SkillOPT-Scaled on one coordination task."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "external/skillopt/scripts"))
sys.path.insert(0, str(Path(__file__).parent))
import train  # noqa: E402
from coord_adapter import ADAPTERS, scaled_options  # noqa: E402

train._ENV_REGISTRY.update(ADAPTERS)
sys.argv[1:] = scaled_options(sys.argv[1])
train.main()
