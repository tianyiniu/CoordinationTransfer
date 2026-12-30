# Copyright (c) 2025 Lakshya A Agrawal and the GEPA contributors
# https://github.com/gepa-ai/gepa
# Shortened: only what a prompt search needs. The other files of this package are unchanged.

from .stop_condition import (
    CompositeStopper,
    FileStopper,
    MaxMetricCallsStopper,
    MaxReflectionCostStopper,
    StopperProtocol,
)
