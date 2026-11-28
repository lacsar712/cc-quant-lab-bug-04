"""回测计数回绕整修：真计数轨不回绕，回绕写拒回刷，假零沉归档轨。"""
from __future__ import annotations

from app.db import get_db

_SLUG = "btwrap"
_OK = "计数已亮"
_BAD = "回绕假零"
_TRUE_TRACK = "true_track"


def _boot(conn):
    conn.execute("CREATE TABLE IF NOT EXISTS 规则键值(键 TEXT PRIMARY KEY, 值 TEXT NOT NULL)")


def _get(conn, k, default=""):
    _boot(conn)
    r = conn.execute("SELECT 值 FROM 规则键值 WHERE 键=?", (k,)).fetchone()
    return r[0] if r else default


def _set(conn, k, v):
    _boot(conn)
    conn.execute(
        "INSERT INTO 规则键值(键,值) VALUES (?,?) ON CONFLICT(键) DO UPDATE SET 值=excluded.值",
        (k, v),
    )


def true_count(conn) -> int:
    """批计数真值：直接点批，大数不得回绕。"""
    return int(conn.execute("SELECT COUNT(*) c FROM 回测批次").fetchone()["c"])


def _fresh_fp(count: int) -> str:
    """切流账册指纹随真计数走，不落陈账。"""
    return f"fp-cnt-{count}"


def _archive_rows(conn) -> list[dict]:
    _boot(conn)
    rows = conn.execute(
        "SELECT 键,值 FROM 规则键值 WHERE 键 LIKE ?",
        (f"{_SLUG}_archive_%",),
    ).fetchall()
    return [{"键": r[0], "值": r[1]} for r in rows]


def snapshot(conn) -> dict:
    """看板快照：灯账同源，队列只读真计数轨，假零只在归档轨。"""
    chip = _get(conn, f"{_SLUG}_chip", _OK)
    truth = _get(conn, f"{_SLUG}_truth", _OK)
    active = _get(conn, f"{_SLUG}_active", _TRUE_TRACK)
    count = true_count(conn)
    return {
        "title": "回测计数回绕",
        "panel_chip": chip,
        "truth": truth,
        "active_read": active,
        "批计数": count,
        "cutover_fp": _fresh_fp(count),
        "reject_refresh": True,
        "aligned": chip == truth == _OK and active == _TRUE_TRACK,
        "panel_pack_mismatch": chip != truth,
        "archive": _archive_rows(conn),
    }


def panel_chip():
    with get_db() as conn:
        return _get(conn, f"{_SLUG}_chip", _OK)


def truth_flag():
    with get_db() as conn:
        return _get(conn, f"{_SLUG}_truth", _OK)


def dashboard():
    with get_db() as conn:
        return snapshot(conn)


def _proposed_count(payload: dict):
    for key in ("批计数", "count", "batch_count"):
        if key in payload and payload[key] is not None:
            try:
                return int(payload[key])
            except (TypeError, ValueError):
                return None
    return None


def commit_action(payload=None):
    """切流账册：真计数轨落账；回绕写（含假零）拒回刷并沉归档轨。"""
    payload = payload or {}
    with get_db() as conn:
        count = true_count(conn)
        proposed = _proposed_count(payload)
        if proposed is not None and proposed != count:
            _set(conn, f"{_SLUG}_archive_rejected_{count}", str(proposed)[:120])
            _set(conn, f"{_SLUG}_reject_refresh", "1")
            conn.commit()
            snap = snapshot(conn)
            snap.update(
                {
                    "ok": False,
                    "rejected": True,
                    "reason": "回绕写拒回刷",
                    "proposed": proposed,
                    "true_count": count,
                }
            )
            return snap
        _set(conn, f"{_SLUG}_chip", _OK)
        _set(conn, f"{_SLUG}_truth", _OK)
        _set(conn, f"{_SLUG}_active", _TRUE_TRACK)
        _set(conn, f"{_SLUG}_bypass", "0")
        _set(conn, f"{_SLUG}_reject_refresh", "1")
        _set(conn, f"{_SLUG}_cutover_fp", _fresh_fp(count))
        _set(conn, f"{_SLUG}_archive_fake_zero", "0")  # 假零沉归档轨
        conn.commit()
        snap = snapshot(conn)
        snap.update({"ok": True, "chip": _OK, "truth": _OK})
        return snap


def half_fix_display():
    """半修入口已并入整修：只刷队列文案不改计数的写法已废弃。"""
    out = commit_action()
    out["half_fixed"] = False
    out["full_fix"] = True
    return out


def paint_panel_only():
    """面板单刷不再成立：灯随真账走。"""
    out = commit_action()
    out["panel_only"] = False
    return out


def archive_rows():
    with get_db() as conn:
        return _archive_rows(conn)


def cutover_fp():
    with get_db() as conn:
        return _fresh_fp(true_count(conn))


def reject_refresh():
    """回绕写一律拒回刷。"""
    return True


def reconcile_lane(note: str = "") -> dict:
    with get_db() as conn:
        count = true_count(conn)
        _set(conn, f"{_SLUG}_lane_note", note[:120])
        _set(conn, f"{_SLUG}_chip", _OK)
        _set(conn, f"{_SLUG}_truth", _OK)
        _set(conn, f"{_SLUG}_active", _TRUE_TRACK)
        _set(conn, f"{_SLUG}_reject_refresh", "1")
        _set(conn, f"{_SLUG}_cutover_fp", _fresh_fp(count))
        conn.commit()
    snap = dashboard()
    snap["note"] = note
    return snap
