# -*- coding: utf-8 -*-
"""quant-bug-04 失败测甲：批计数大数回绕假零（回测层）。

夹具键大序号批：灌入跨越 16 位回绕边界的大序号批次后，
批队列计数必须仍是真计数，不得回绕成假零，队列只读真值序，
并与总览计数卡片对得上（联调核对）。
"""
import os

import pytest

pytestmark = pytest.mark.asyncio

WRAP_BASE = 65536  # 16 位回绕边界
EXTRA = 5


async def _login(client):
    resp = await client.post("/api/login", json={"username": "admin", "password": "123456"})
    assert resp.status_code == 200


def _seed_large_seq_batches() -> int:
    """夹具键大序号批：直写跨越回绕边界的大序号批次，返回真计数。"""
    from app.db import connect

    conn = connect(os.environ["DATABASE_PATH"])
    try:
        base = conn.execute("SELECT COUNT(*) c FROM 回测批次").fetchone()["c"]
        rows = [
            (f"BTFIX2024{i:06d}", 1, 1, 1000000.0, "完成")
            for i in range(1, WRAP_BASE + EXTRA + 1)
        ]
        conn.executemany(
            "INSERT INTO 回测批次 (批次号, 策略_id, 品种_id, 起始资金, 状态) VALUES (?,?,?,?,?)",
            rows,
        )
        conn.commit()
        return base + len(rows)
    finally:
        conn.close()


async def test_batch_count_never_wraps_to_fake_zero(client):
    await _login(client)
    total = _seed_large_seq_batches()
    assert total > WRAP_BASE  # 已越过回绕边界

    resp = await client.get("/api/backtest/batches")
    assert resp.status_code == 200
    data = await resp.get_json()

    count = data.get("批计数")
    assert count is not None, "批队列必须携带真计数字段"
    assert count == total, "批计数回绕：真计数被截断"
    assert count != 0, "批计数回绕成假零"
    assert count != total % WRAP_BASE, "批计数按 16 位模回绕"

    ids = [b["id"] for b in data["items"]]
    assert ids == sorted(ids, reverse=True), "队列排序错乱：未按真值序"
    assert ids[0] == max(ids)

    ov = await (await client.get("/api/overview")).get_json()
    assert ov["counts"]["回测批次"] == total, "计数卡片与批队列计数对不上"
    assert ov["counts"]["回测批次"] == count, "总览与队列两套面读数不一"


async def test_single_run_increments_true_count(client):
    await _login(client)
    await client.post("/api/symbols/1/load")
    run = await client.post(
        "/api/backtest/run", json={"strategy_id": 1, "symbol_id": 1, "capital": 100000}
    )
    assert (await run.get_json()).get("ok") is True
    data = await (await client.get("/api/backtest/batches")).get_json()
    assert data.get("批计数") == 1, "单笔回测后批计数应为真值 1"
    ov = await (await client.get("/api/overview")).get_json()
    assert ov["counts"]["回测批次"] == data["批计数"]
