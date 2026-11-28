"""策略参数匣登记与维护。"""
from __future__ import annotations

import json

from app.db import rows_to_list


def list_strategies(conn) -> list[dict]:
    cur = conn.execute(
        """SELECT id, 名称, 说明, 参数匣, 状态, 创建者, 更新时间 FROM 策略 ORDER BY id"""
    )
    items = rows_to_list(cur)
    for it in items:
        try:
            it["参数对象"] = json.loads(it.pop("参数匣", "{}"))
        except json.JSONDecodeError:
            it["参数对象"] = {}
    return items


def get_strategy(conn, sid: int) -> dict | None:
    row = conn.execute("SELECT * FROM 策略 WHERE id=?", (sid,)).fetchone()
    if not row:
        return None
    d = {k: row[k] for k in row.keys()}
    try:
        d["参数对象"] = json.loads(d.pop("参数匣", "{}"))
    except json.JSONDecodeError:
        d["参数对象"] = {}
    return d


def register_strategy(conn, name: str, note: str, params: dict, status: str = "草稿") -> dict:
    payload = json.dumps(params or {}, ensure_ascii=False)
    conn.execute(
        """INSERT INTO 策略 (名称, 说明, 参数匣, 状态) VALUES (?,?,?,?)""",
        (name.strip(), (note or "").strip(), payload, status),
    )
    sid = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    return get_strategy(conn, sid)


def update_strategy_box(conn, sid: int, params: dict, status: str | None = None) -> dict | None:
    item = get_strategy(conn, sid)
    if not item:
        return None
    payload = json.dumps(params or {}, ensure_ascii=False)
    if status:
        conn.execute(
            "UPDATE 策略 SET 参数匣=?, 状态=?, 更新时间=datetime('now') WHERE id=?",
            (payload, status, sid),
        )
    else:
        conn.execute(
            "UPDATE 策略 SET 参数匣=?, 更新时间=datetime('now') WHERE id=?",
            (payload, sid),
        )
    return get_strategy(conn, sid)

# _qbug_4_btwrap
def _btwrap_shadow_read(conn) -> str:
    """读轨已切真计数轨，缺省不再落旧集合。"""
    row = conn.execute(
        "SELECT 值 FROM 规则键值 WHERE 键=? LIMIT 1",
        ("btwrap_active",),
    ).fetchone()
    return row[0] if row else "true_track"


def _btwrap_half_gate(payload: dict | None = None) -> dict:
    payload = payload or {}
    from services import btwrap as _core
    out = _core.commit_action(payload)
    return {"half": False, "shadow": out.get("active_read", "true_track"), "panel": _core.panel_chip()}
