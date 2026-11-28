# -*- coding: utf-8 -*-
"""quant-bug-04 争用失败测：双计数并发回绕互盖。

并发双请求顶计数：两笔回测批并发落库，计数须恰好 +2 不互盖；
并发整修动作不得把真假计数轨写花；回绕写一律拒回刷、假零沉归档。
"""
import asyncio

import pytest

pytestmark = pytest.mark.asyncio


async def _login(client):
    resp = await client.post("/api/login", json={"username": "admin", "password": "123456"})
    assert resp.status_code == 200


async def _batch_count(client):
    data = await (await client.get("/api/backtest/batches")).get_json()
    return data["批计数"]


async def test_concurrent_backtest_runs_no_lost_count(client):
    await _login(client)
    await client.post("/api/symbols/1/load")
    before = await _batch_count(client)
    r1, r2 = await asyncio.gather(
        client.post(
            "/api/backtest/run", json={"strategy_id": 1, "symbol_id": 1, "capital": 100000}
        ),
        client.post(
            "/api/backtest/run", json={"strategy_id": 1, "symbol_id": 1, "capital": 100000}
        ),
    )
    j1, j2 = await r1.get_json(), await r2.get_json()
    assert j1.get("ok") is True and j2.get("ok") is True
    assert j1["batch_id"] != j2["batch_id"], "并发互盖：两批同号"
    after = await _batch_count(client)
    assert after == before + 2, "并发双计数互盖或回绕"


async def test_concurrent_commit_actions_keep_tracks_aligned(client):
    await _login(client)
    a, b = await asyncio.gather(
        client.post("/api/btwrap/动作", json={}),
        client.post("/api/btwrap/动作", json={}),
    )
    ja, jb = await a.get_json(), await b.get_json()
    assert ja.get("ok") is True and jb.get("ok") is True
    board = await (await client.get("/api/btwrap/看板")).get_json()
    assert board["aligned"] is True, "并发整修后真假计数轨仍错位"
    assert board["truth"] == "计数已亮" == board["panel_chip"]
    assert board["active_read"] == "true_track"


async def test_wrapped_write_rejected_and_archived(client):
    await _login(client)
    await client.post("/api/symbols/1/load")
    run = await client.post("/api/backtest/run", json={"strategy_id": 1, "symbol_id": 1})
    assert (await run.get_json()).get("ok") is True
    before = await _batch_count(client)
    assert before >= 1

    rej = await client.post("/api/btwrap/动作", json={"批计数": 0})
    jj = await rej.get_json()
    assert jj.get("ok") is False, "回绕假零写未被拒"
    assert jj.get("rejected") is True
    assert jj.get("true_count") == before

    board = await (await client.get("/api/btwrap/看板")).get_json()
    assert board["truth"] == "计数已亮", "回绕写污染真计数轨"
    assert board["reject_refresh"] is True
    assert await _batch_count(client) == before, "拒回刷后真计数被改"
    archive = board.get("archive") or []
    assert any(str(row.get("值")) == "0" for row in archive), "假零未沉归档轨"
