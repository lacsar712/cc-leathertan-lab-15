# -*- coding: utf-8 -*-
"""LT-15 · 失败测乙：中和合账附页把缺渗透洞标成可外发绿。

复现要求：
- 合账附页（中和复鞣页的附页）不得把「缺渗透」洞标成绿。
- 有洞匣只读归档，不得对外显示外发放行。
- 单工序绿灯不得冒充三账轨。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import lt15_kit as k


def _fixture(tmp_path, monkeypatch):
    db, _auth, _seed, _http = k.fresh(tmp_path, monkeypatch)
    ts = db.now_iso()

    # 铬滴定齐（8.0），但渗透缺账（中和复鞣 retan_pct 为空/0），含水齐。
    k.insert(
        db,
        "tan_drum",
        {
            "drum_no": "DRUM-P1",
            "hide_lot": "HIDE-P1",
            "chrome_pct": 8.0,
            "status": "已完成",
            "note": "滴定齐",
            "actor": "fixture",
            "created_at": ts,
            "updated_at": ts,
        },
    )
    k.insert(
        db,
        "neutral_retan",
        {
            "neut_no": "NEUT-P1",
            "drum_no": "DRUM-P1",
            "retan_pct": 0.0,
            "status": "已完成",
            "note": "渗透空槽",
            "actor": "fixture",
            "created_at": ts,
            "updated_at": ts,
        },
    )
    k.make_dry(db, "DRY-P1", "DRUM-P1", 10.0, status="已完成")
    return db, k.login("dispatcher")


def test_appendix_does_not_paint_missing_penetration_green(tmp_path, monkeypatch):
    """中和合账附页：缺渗透洞须显红、明确点名，不得可外发。"""
    _db, token = _fixture(tmp_path, monkeypatch)

    st, data = k.call("GET", "/api/gate/appendix?drum_no=DRUM-P1", token=token)
    assert st == 200, data
    assert data["green"] is False, data
    assert data["external_release"] is False, data
    assert any("渗透" in h for h in data["holes"]), data
    ledgers = data["ledgers"]
    assert ledgers["penetration"]["ok"] is False, ledgers
    assert ledgers["chrome"]["ok"] is True, ledgers
    assert ledgers["moisture"]["ok"] is True, ledgers


def test_neuts_screen_appendix_shows_penetration_hole(tmp_path, monkeypatch):
    """中和复鞣工序页附页分席修：附页直接读三账集合引用，洞项逐条点名。"""
    _db, token = _fixture(tmp_path, monkeypatch)

    st, data = k.call("GET", "/api/neuts/appendix?drum_no=DRUM-P1", token=token)
    assert st == 200, data
    assert data["cert_code"] is None, data
    assert data["external_release"] is False, data
    assert any("渗透" in h for h in data["holes"]), data


def test_issue_blocked_and_archived_readonly_for_penetration_hole(tmp_path, monkeypatch):
    """有洞匣只读归档：放证被拒后归档匣可读，但永远不带外发放行标记。"""
    db, token = _fixture(tmp_path, monkeypatch)
    before = k.seq_now(db)
    assert isinstance(before, int)

    st, resp = k.call("POST", "/api/certs/issue", {"drum_no": "DRUM-P1", "grade": 8.0}, token)
    assert st in (400, 409), resp
    assert any("渗透" in h for h in resp.get("holes", [])), resp
    assert k.seq_now(db) == before

    st, box = k.call("GET", "/api/gate/archive?drum_no=DRUM-P1", token=token)
    assert st == 200, box
    assert box["items"], box
    for item in box["items"]:
        assert item["readonly"] is True, item
        assert item["external_release"] is False, item
    assert "渗透" in str(box["items"][0].get("holes")), box


def test_penetration_missing_but_drum_screen_not_green(tmp_path, monkeypatch):
    """单工序绿灯不等于三账轨：转鼓册即使滴定齐，缺渗透也不得显示三账绿。"""
    db, _token = _fixture(tmp_path, monkeypatch)
    token = k.login("dispatcher")

    st, data = k.call("GET", "/api/drums/ledger?drum_no=DRUM-P1", token=token)
    assert st == 200, data
    assert data["ledgers"]["chrome"]["ok"] is True, data
    assert data["ledgers"]["penetration"]["ok"] is False, data
    assert data["green"] is False, data
    assert any("渗透" in h for h in data["holes"]), data


def test_three_ledgers_all_ok_only_after_filling_hole(tmp_path, monkeypatch):
    """补齐渗透后三账齐，正式证码可落且三处同码。"""
    db, _token = _fixture(tmp_path, monkeypatch)
    with db.connect() as conn:
        conn.execute(
            "UPDATE neutral_retan SET retan_pct=?, updated_at=? WHERE drum_no=?",
            (4.0, db.now_iso(), "DRUM-P1"),
        )
        conn.commit()

    token = k.login("dispatcher")
    st, resp = k.call(
        "POST", "/api/certs/issue", {"drum_no": "DRUM-P1", "cert_no": "CERT-P1", "grade": 7.0}, token
    )
    assert st == 200, resp
    code = resp["item"]["cert_code"]
    assert code

    st, view = k.call("GET", "/api/gate/appendix?drum_no=DRUM-P1", token=token)
    assert view["cert_code"] == code and view["external_release"] is True, view
    st, view2 = k.call("GET", "/api/gate/inspect?drum_no=DRUM-P1", token=token)
    assert view2["cert_code"] == code and view2["external_release"] is True, view2
