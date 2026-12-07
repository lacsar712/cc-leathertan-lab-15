# -*- coding: utf-8 -*-
"""LT-15 三账放证复现夹具。

三个测试源各自独立运行；本夹具只做：
1. 切到临时 sqlite 目录并重载后端模块；
2. 提供双会话 HTTP 调用（直接走 http_core.handle，不另起进程）。

注意：不提供任何生产实现，测试在实现前必须是红的。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

_RELOAD = {"db", "auth", "seed", "session_util", "http_core", "main"}


def fresh(tmp_path, monkeypatch):
    """换库 → 重载后端模块 → 建表与用户。每次换成独立临时库，杜绝线程外残留连接。"""
    data = Path(tmp_path).resolve() / "lt15run"
    monkeypatch.setenv("LEATHERTAN_DATA", str(data))
    monkeypatch.setenv("LAB_FRONTEND", str(ROOT / "frontend"))
    _PRISTINE["next_code"] = None
    for name in list(sys.modules):
        if name in _RELOAD or name.startswith("services"):
            del sys.modules[name]
    import db  # noqa: F401
    import auth  # noqa: F401
    import seed  # noqa: F401
    import http_core  # noqa: F401
    db.ensure_db()
    auth.ensure_users()
    _PRISTINE["next_code"] = seq_now(db)
    return db, auth, seed, http_core


_PRISTINE = {"next_code": None}


def expected_next_code():
    """本测试首建库时的证码序号；有洞放证须保持它不动。"""
    assert isinstance(_PRISTINE["next_code"], int), "证码序号未初始化"
    return int(_PRISTINE["next_code"])


def call(method, path, body=None, token=None):
    """单次双会话调用。返回 (status, json)。"""
    import http_core

    cookies = {}
    headers = {}
    if token:
        cookies["leathertan_session"] = token
        headers["X-Leathertan-Token"] = token
    st, raw, _ct, _set_cookie, _del_cookie, _redir = http_core.handle(
        method, path, body or {}, cookies, headers
    )
    try:
        data = json.loads(raw.decode("utf-8")) if raw else {}
    except Exception:
        data = {}
    return st, data


def login(username="dispatcher", password="leathertan"):
    st, data = call("POST", "/api/login", {"username": username, "password": password})
    assert st == 200, (st, data)
    assert data.get("token"), data
    return data["token"]


def insert(db, table, row):
    cols = list(row)
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO " + table + " (" + ",".join(cols) + ") VALUES (" + ",".join("?" for _ in cols) + ")",
            [row[c] for c in cols],
        )
        conn.commit()
    return row


def seq_now(db):
    """证码序号；实现前表不存在时返回 None，让测试先红在接口断言上。"""
    with db.connect() as conn:
        try:
            row = conn.execute("SELECT next_code FROM cert_code_seq WHERE id=1").fetchone()
            return int(row["next_code"]) if row else None
        except Exception:
            return None


def rows(db, sql, params=()):
    with db.connect() as conn:
        return [dict(r) for r in conn.execute(sql, params).fetchall()]


def one(db, sql, params=()):
    with db.connect() as conn:
        r = conn.execute(sql, params).fetchone()
    return dict(r) if r else None


def make_cert(db, cert_no, drum_no, status="草稿", grade=8.0, note=""):
    ts = db.now_iso()
    return insert(
        db,
        "tan_cert",
        {
            "cert_no": cert_no,
            "drum_no": drum_no,
            "grade": grade,
            "status": status,
            "note": note,
            "actor": "fixture",
            "created_at": ts,
            "updated_at": ts,
        },
    )


def make_drum(db, drum_no, hide_lot, chrome_pct, status="已完成"):
    ts = db.now_iso()
    return insert(
        db,
        "tan_drum",
        {
            "drum_no": drum_no,
            "hide_lot": hide_lot,
            "chrome_pct": chrome_pct,
            "status": status,
            "note": "fixture",
            "actor": "fixture",
            "created_at": ts,
            "updated_at": ts,
        },
    )


def make_neut(db, neut_no, drum_no, retan_pct, status="已完成"):
    ts = db.now_iso()
    return insert(
        db,
        "neutral_retan",
        {
            "neut_no": neut_no,
            "drum_no": drum_no,
            "retan_pct": retan_pct,
            "status": status,
            "note": "fixture",
            "actor": "fixture",
            "created_at": ts,
            "updated_at": ts,
        },
    )


def make_dry(db, dry_no, drum_no, moisture_pct, status="已完成"):
    ts = db.now_iso()
    return insert(
        db,
        "dry_set",
        {
            "dry_no": dry_no,
            "drum_no": drum_no,
            "moisture_pct": moisture_pct,
            "status": status,
            "note": "fixture",
            "actor": "fixture",
            "created_at": ts,
            "updated_at": ts,
        },
    )
