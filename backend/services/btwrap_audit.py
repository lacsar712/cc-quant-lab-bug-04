"""回测计数回绕审计汇总。"""
from __future__ import annotations

from services import btwrap as core
from services import btwrap_cutover as cut
from services import btwrap_dualwrite as dual


def audit_summary():
    return {
        "core": core.dashboard(),
        "cutover": cut.board(),
        "dual": dual.dual_board(),
        "half": core.half_fix_display(),
    }
