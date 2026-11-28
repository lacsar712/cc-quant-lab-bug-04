# -*- coding: utf-8 -*-
"""quant-bug-04 失败测乙：说明层把回绕影误标真计数绿。

说明/总览层不得把回绕假零的影子轨误标成真计数绿灯；
看板切流账册须拒回刷、假零沉归档轨，研究台活动流与批队列对得上。
"""
import pytest

pytestmark = pytest.mark.asyncio


async def _login(client):
    resp = await client.post("/api/login", json={"username": "admin", "password": "123456"})
    assert resp.status_code == 200


async def test_overview_chip_not_fake_green(client):
    await _login(client)
    ov = await (await client.get("/api/overview")).get_json()
    assert ov.get("btwrap_chip") == "计数已亮"
    assert ov.get("btwrap_truth") == "计数已亮", "说明层把回绕影误标真计数"
    assert ov.get("btwrap_aligned") is True, "说明层灯账不符仍假绿"


async def test_board_truth_track_and_archive(client):
    await _login(client)
    board = await (await client.get("/api/btwrap/看板")).get_json()
    assert board["panel_chip"] == "计数已亮"
    assert board["truth"] == "计数已亮", "真值轨仍挂回绕假零"
    assert board["aligned"] is True
    assert board["panel_pack_mismatch"] is False
    assert board["active_read"] == "true_track", "队列未切真计数轨"
    assert board["reject_refresh"] is True, "回绕写未拒回刷"
    assert board["cutover_fp"] not in ("stale", "stale-fp"), "切流账册指纹仍是陈账"
    archive = board.get("archive") or []
    assert archive, "假零未沉归档轨"


async def test_activity_stream_matches_batch_queue(client):
    await _login(client)
    await client.post("/api/symbols/1/load")
    run = await client.post("/api/backtest/run", json={"strategy_id": 1, "symbol_id": 1})
    rj = await run.get_json()
    assert rj.get("ok") is True

    ov = await (await client.get("/api/overview")).get_json()
    backs = [a for a in ov["activity"] if a["类型"] == "回测"]
    assert backs and backs[0]["标记"] == rj["batch_code"], "活动流与批队列对不上"

    batches = await (await client.get("/api/backtest/batches")).get_json()
    assert ov["counts"]["回测批次"] == batches["批计数"], "计数卡片与队列计数分轨对不上"
