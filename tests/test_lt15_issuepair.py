# -*- coding: utf-8 -*-
"""LT-15 · 争用失败测：同皮卷双放行员抢放证（工程形态甲）。

形态甲：任一有洞 → 同事务回撤放证；三账齐 → 单事务分配证码。
本源只守争用与回撤：
- 双会话并发只能落一笔正式证码；
- 有洞请求不占证码、回撤后进只读归档；
- 顺序重放第二笔必冲突。
"""
from __future__ import annotations

import threading

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import lt15_kit as k


def _fixture(tmp_path, monkeypatch):
    db, _auth, _seed, _http = k.fresh(tmp_path, monkeypatch)
    k.make_drum(db, "DRUM-R1", "HIDE-R1", 8.0, status="已完成")
    k.make_neut(db, "NEUT-R1", "DRUM-R1", 4.0, status="已完成")
    k.make_dry(db, "DRY-R1", "DRUM-R1", 10.0, status="已完成")
    return db


def test_two_releasers_same_drum_only_one_cert(tmp_path, monkeypatch):
    """双会话并发放证同一皮卷：只留一笔正式证码。"""
    db = _fixture(tmp_path, monkeypatch)

    tokens = [k.login("dispatcher"), k.login("dispatcher")]
    results: list[tuple[int, dict]] = []
    barrier = threading.Barrier(2)

    def _issue(token):
        barrier.wait()
        results.append(k.call("POST", "/api/certs/issue", {"drum_no": "DRUM-R1", "grade": 8.0}, token))

    threads = [threading.Thread(target=_issue, args=(t,)) for t in tokens]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    codes = k.rows(db, "SELECT id, cert_code FROM tan_cert WHERE drum_no=? AND cert_code IS NOT NULL", ("DRUM-R1",))
    assert len(codes) == 1, f"双放行员只应留一笔正式证码，实际={codes}"

    ok_count = sum(1 for st, _ in results if st == 200)
    assert ok_count == 1, f"只应有一个放行成功，实际={results}"
    rejected = [st for st, _ in results if st != 200]
    assert rejected and all(st in (400, 409) for st in rejected), f"失败一方须明确拒绝，实际={results}"

    all_codes = k.rows(db, "SELECT cert_code FROM tan_cert WHERE cert_code IS NOT NULL ORDER BY id")
    assert len(all_codes) == 1, all_codes


def test_second_issue_after_first_is_conflict(tmp_path, monkeypatch):
    """顺序重放：第一笔已成，第二笔同卷放证必冲突，且不新增证码。"""
    db = _fixture(tmp_path, monkeypatch)
    token = k.login("dispatcher")

    st, first = k.call("POST", "/api/certs/issue", {"drum_no": "DRUM-R1", "cert_no": "CERT-R1", "grade": 8.0}, token)
    assert st == 200, first
    code = first["item"]["cert_code"]
    assert code

    before = k.seq_now(db)
    st, second = k.call("POST", "/api/certs/issue", {"drum_no": "DRUM-R1", "grade": 8.0}, token)
    assert st == 409, second
    assert k.seq_now(db) == before, "第二笔不得再发证码"

    count = k.one(db, "SELECT COUNT(*) AS c FROM tan_cert WHERE drum_no=? AND cert_code IS NOT NULL", ("DRUM-R1",))
    assert count["c"] == 1, count


def test_concurrent_holed_attempts_consume_no_code_and_archive_readonly(tmp_path, monkeypatch):
    """有洞争用：两笔同事务回撤，证码不涨，归档只读且永不外发。"""
    db, _auth, _seed, _http = k.fresh(tmp_path, monkeypatch)
    k.make_drum(db, "DRUM-R2", "HIDE-R2", 8.0, status="已完成")
    k.insert(
        db,
        "neutral_retan",
        {
            "neut_no": "NEUT-R2",
            "drum_no": "DRUM-R2",
            "retan_pct": 0.0,
            "status": "已完成",
            "note": "缺渗透",
            "actor": "fixture",
            "created_at": db.now_iso(),
            "updated_at": db.now_iso(),
        },
    )
    k.make_dry(db, "DRY-R2", "DRUM-R2", 10.0, status="已完成")

    tokens = [k.login("dispatcher"), k.login("dispatcher")]
    results: list[tuple[int, dict]] = []
    barrier = threading.Barrier(2)

    def _issue(token):
        barrier.wait()
        results.append(k.call("POST", "/api/certs/issue", {"drum_no": "DRUM-R2", "grade": 8.0}, token))

    threads = [threading.Thread(target=_issue, args=(t,)) for t in tokens]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    before = k.expected_next_code()
    assert k.seq_now(db) == before, "有洞请求不得占证码"
    assert all(st in (400, 409) for st, _ in results), results
    assert all(any("渗透" in h for h in body.get("holes", [])) for _st, body in results), results

    codes = k.one(db, "SELECT COUNT(*) AS c FROM tan_cert WHERE drum_no=? AND cert_code IS NOT NULL", ("DRUM-R2",))
    assert codes["c"] == 0, codes

    st, box = k.call("GET", "/api/gate/archive?drum_no=DRUM-R2", token=tokens[0])
    assert st == 200, box
    assert len(box["items"]) == 2, box
    for item in box["items"]:
        assert item["readonly"] is True, item
        assert item["external_release"] is False, item
        assert "渗透" in str(item.get("holes")), item
