"""回测计数回绕切流账册：只认真计数轨，回绕写拒回刷。"""
from __future__ import annotations

from services import btwrap as core


def board():
    d = core.dashboard()
    d["cutover_fp"] = core.cutover_fp()
    d["reject_refresh"] = core.reject_refresh()
    return d


def append_cutover(ref_id: int, note: str = "") -> dict:
    core.reconcile_lane(note or f"cutover-{ref_id}")
    d = board()
    d["ref_id"] = ref_id
    return d


def stale_refresh_guard() -> dict:
    return {"reject_refresh": core.reject_refresh(), "stale": False, "chip": core.panel_chip()}
