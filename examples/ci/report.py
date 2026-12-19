# SPDX-License-Identifier: Apache-2.0
"""Retain the source checkout command for the installed report adapter."""

from canary_evidence.report import main


if __name__ == "__main__":
    raise SystemExit(main())
