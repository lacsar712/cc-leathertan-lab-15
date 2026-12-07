# -*- coding: utf-8 -*-
"""LT-15 · 失败测甲：章面已绿，铬滴定账仍空槽。

复现要求：
- 签章终审屏（seal）在铬滴定账空槽时必须灭灯，不得沿用旧绿。
- 有洞点放证：整笔回撤，证码不涨，洞项写进只读归档。
- 收皮台不得刷出假完工徽。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import lt15_kit as k


def _fixture(tmp_path, monkeypatch):
    db, _auth, _seed, _http = k.fresh(tmp_path, monkeypatch)
    ts = db.now_iso()

    # 铬滴定空槽：有转鼓册记录，但滴定值为空（0），且状态假绿为已完成。
    k.insert(
        db,
        "tan_drum",
        {
            "drum_no": "DRUM-T1",
            "hide_lot": "HIDE-T1",
            "chrome_pct": 0.0,
            "status": "已完成",
            "note": "空槽滴定",
            "actor": "fixture",
            "created_at": ts,
            "updated_at": ts,
        },
    )
    k.make_neut(db, "NEUT-T1", "DRUM-T1", 4.0, status="已完成")
    k.make_dry(db, "DRY-T1", "DRUM-T1", 10.0, status="已完成")
    k.insert(
        db,
        "raw_hide",
        {
            "hide_lot": "HIDE-T1",
            "species": "黄牛",
            "wet_kg": 12.0,
            "status": "已完成",
            "note": "点收",
            "actor": "fixture",
            "created_at": ts,
            "updated_at": ts,
        },
    )
    return db, k.login("dispatcher")


def test_seal_dark_when_chrome_slot_empty(tmp_path, monkeypatch):
    """章面已绿是假绿：铬滴定账空槽时，终审章面必须先灭。"""
    _db, token = _fixture(tmp_path, monkeypatch)

    st, data = k.call("GET", "/api/gate/seal?drum_no=DRUM-T1", token=token)
    assert st == 200, data
    assert data["green"] is False, data
    assert data["seal"] != "green", data
    assert any("铬" in h for h in data["holes"]), data

    ledgers = data["ledgers"]
    assert ledgers["chrome"]["ok"] is False, ledgers
    assert ledgers["penetration"]["ok"] is True, ledgers
    assert ledgers["moisture"]["ok"] is True, ledgers


def test_holed_issue_rolls_back_code_and_archives_holes(tmp_path, monkeypatch):
    """有洞点放证：同事务回撤，证码不涨，洞项逐条入归档。"""
    db, token = _fixture(tmp_path, monkeypatch)
    before = k.seq_now(db)
    assert isinstance(before, int), "证码序号表应已初始化"

    st, data = k.call("POST", "/api/certs/issue", {"drum_no": "DRUM-T1", "grade": 8.0}, token)
    assert st in (400, 409), data
    assert any("铬" in h for h in data.get("holes", [])), data

    assert k.seq_now(db) == before, "有洞放证不得推动证码"
    issued = k.one(
        db,
        "SELECT COUNT(*) AS c FROM tan_cert WHERE drum_no=? AND cert_code IS NOT NULL",
        ("DRUM-T1",),
    )
    assert issued["c"] == 0, "有洞放证不得落任何正式证码"

    archive = k.rows(db, "SELECT * FROM cert_issue_archive WHERE drum_no=? ORDER BY id DESC", ("DRUM-T1",))
    assert archive, "有洞放证须进只读归档匣"
    joined = "|".join(str(r.get("holes") or "") for r in archive)
    assert "铬" in joined, joined

    # 收皮台禁刷假完工徽。
    st, board = k.call("GET", "/api/gate/hides_board", token=token)
    assert st == 200, board
    item = next(i for i in board["items"] if i["hide_lot"] == "HIDE-T1")
    assert item["complete_badge"] is False, item
    assert any("铬" in h for h in item["holes"]), item


def test_chrome_ledger_book_red_on_drums_screen(tmp_path, monkeypatch):
    """转鼓滴定册分席修：空槽在滴定册上必须显红，不得以工序完成冒充三账齐。"""
    _db, token = _fixture(tmp_path, monkeypatch)

    st, data = k.call("GET", "/api/drums/ledger?drum_no=DRUM-T1", token=token)
    assert st == 200, data
    assert data["focus"] == "chrome", data
    assert data["ledgers"]["chrome"]["ok"] is False, data
    assert data["green"] is False, data
    assert any("铬" in h for h in data["holes"]), data


def test_moisture_ledger_book_red_on_dries_screen(tmp_path, monkeypatch):
    """干燥含水册分席修：含水超限单册显红，放证口同拒。"""
    db, _token = _fixture(tmp_path, monkeypatch)

    # 另一卷：铬/渗透齐，含水超限且状态假绿。
    k.make_drum(db, "DRUM-T2", "HIDE-T2", 8.0, status="已完成")
    k.make_neut(db, "NEUT-T2", "DRUM-T2", 4.0, status="已完成")
    k.make_dry(db, "DRY-T2", "DRUM-T2", 15.0, status="已完成")

    token = k.login("dispatcher")
    st, data = k.call("GET", "/api/dries/ledger?drum_no=DRUM-T2", token=token)
    assert st == 200, data
    assert data["focus"] == "moisture", data
    assert data["ledgers"]["moisture"]["ok"] is False, data
    assert data["green"] is False, data
    assert any("含水" in h for h in data["holes"]), data

    before = k.seq_now(db)
    st, resp = k.call("POST", "/api/certs/issue", {"drum_no": "DRUM-T2", "grade": 8.0}, token)
    assert st in (400, 409), resp
    assert any("含水" in h for h in resp.get("holes", [])), resp
    assert k.seq_now(db) == before, "含水超限不得推证码"


def test_complete_three_ledgers_show_same_code_on_three_boards(tmp_path, monkeypatch):
    """三账齐套才放证：同一正式证码同时出现在签发表、合账附页、客商占验区。"""
    db, _token = _fixture(tmp_path, monkeypatch)
    k.make_drum(db, "DRUM-T3", "HIDE-T3", 8.0, status="已完成")
    k.make_neut(db, "NEUT-T3", "DRUM-T3", 4.0, status="已完成")
    k.make_dry(db, "DRY-T3", "DRUM-T3", 10.0, status="已完成")

    token = k.login("dispatcher")
    st, resp = k.call(
        "POST", "/api/certs/issue", {"drum_no": "DRUM-T3", "cert_no": "CERT-T3", "grade": 7.5}, token
    )
    assert st == 200, resp
    cert_code = resp["item"]["cert_code"]
    assert cert_code, resp

    # 签发表主屏
    st, listing = k.call("GET", "/api/certs", token=token)
    assert st == 200, listing
    codes = [i.get("cert_code") for i in listing["items"]]
    assert cert_code in codes, listing

    # 鞣革工序合账附页 + 客商占验区 同码
    for url in (
        "/api/gate/appendix?drum_no=DRUM-T3",
        "/api/gate/inspect?drum_no=DRUM-T3",
        "/api/neuts/appendix?drum_no=DRUM-T3",
    ):
        st, view = k.call("GET", url, token=token)
        assert st == 200, (url, view)
        assert view.get("cert_code") == cert_code, (url, view)
        assert view.get("external_release") is True, (url, view)


def test_single_process_green_cannot_forge_cert(tmp_path, monkeypatch):
    """禁单工序绿灯冒充三账轨：直接写已签发必须被三账门闩拒绝。"""
    db, token = _fixture(tmp_path, monkeypatch)

    st, resp = k.call(
        "POST",
        "/api/certs",
        {"cert_no": "CERT-FAKE", "drum_no": "DRUM-T1", "grade": 8.0, "status": "已签发"},
        token,
    )
    assert st == 400, resp
    assert "铬" in str(resp.get("error") or ""), resp
    assert k.seq_now(db) == k.expected_next_code(), "伪证不得推证码"
    assert k.one(
        db, "SELECT COUNT(*) AS c FROM tan_cert WHERE cert_code IS NOT NULL"
    )["c"] == 0
