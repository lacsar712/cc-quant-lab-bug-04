"""回测计数回绕双写：真计数轨与归档轨分轨，假零只沉归档轨。"""
from __future__ import annotations

from services import btwrap as core


def dual_board():
    d = core.dashboard()
    d["dual_chip"] = core.panel_chip()
    d["archive_count"] = len(core.archive_rows())
    return d


def apply_dualwrite(note: str = "") -> dict:
    core.reconcile_lane(note or "dualwrite")
    out = dual_board()
    out["truth"] = core.truth_flag()
    out["archive"] = core.archive_rows()
    return out


def mirror_live_flag(live: str = "") -> dict:
    chip = core.panel_chip()
    live_flag = live or chip
    return {"live_flag": live_flag, "dual_chip": chip, "mismatch": live_flag != chip}
