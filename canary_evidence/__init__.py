# SPDX-License-Identifier: Apache-2.0
"""Offline evaluation of incomplete canary telemetry."""

from .core import cannot_resolve, verdict
from .evaluator import compare, evaluate
from .schema import loads

__version__ = "0.1.0"
__all__ = ["cannot_resolve", "compare", "evaluate", "loads", "verdict"]
