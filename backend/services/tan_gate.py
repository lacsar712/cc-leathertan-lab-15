# -*- coding: utf-8 -*-
"""联读门闩 · 皮革鞣制台。"""
from __future__ import annotations
from typing import Any
from db import connect


def snapshot(ref: str = "") -> dict[str, Any]:
    with connect() as conn:
        packs = {
        "hides": conn.execute("SELECT * FROM raw_hide ORDER BY id DESC LIMIT 8").fetchall(),
        "limes": conn.execute("SELECT * FROM lime_unhair ORDER BY id DESC LIMIT 8").fetchall(),
        "pickles": conn.execute("SELECT * FROM pickle_bath ORDER BY id DESC LIMIT 8").fetchall(),
        "drums": conn.execute("SELECT * FROM tan_drum ORDER BY id DESC LIMIT 8").fetchall(),
        "neuts": conn.execute("SELECT * FROM neutral_retan ORDER BY id DESC LIMIT 8").fetchall(),
        "dyes": conn.execute("SELECT * FROM dye_fatliquor ORDER BY id DESC LIMIT 8").fetchall(),
        "dries": conn.execute("SELECT * FROM dry_set ORDER BY id DESC LIMIT 8").fetchall(),
        "certs": conn.execute("SELECT * FROM tan_cert ORDER BY id DESC LIMIT 8").fetchall(),
        }
    out = {k: [dict(r) for r in rows] for k, rows in packs.items()}
    checks = []
    for k, rows in out.items():
        ok = bool(rows)
        checks.append({
            "title": k,
            "ok": ok,
            "detail": ("已有记录" if ok else "尚无记录") + (f" · 引用={ref}" if ref else ""),
        })
    from services.rules import rules_bundle
    return {
        "ref": ref,
        "pages": out,
        "rules": rules_bundle(),
        "readiness": {
            "summary_zh": "联读齐套概览（基线占位，功能题再钉门闩）",
            "checks": checks,
        },
    }


def triage() -> dict[str, Any]:
    items = []
    snap = snapshot()
    for c in snap["readiness"]["checks"]:
        if not c["ok"]:
            items.append({"kind": "缺册", "ref": c["title"], "text": c["detail"]})
    from services.rules import all_rule_entries
    for e in all_rule_entries():
        if e.get("status") in {"草稿", "试硫", "试排", "试压", "试灰", "试酸", "失败"}:
            items.append({"kind": "规则提示", "ref": e["slug"], "text": e["hint"]})
    return {"count": len(items), "items": items}


def board() -> dict[str, Any]:
    t = triage()
    from services.rules import rules_bundle
    return {"title": '皮革鞣制台', "triage": t, "chain": '生皮点收 → 浸灰脱毛 → 软化浸酸 → 鞣制转鼓 → 中和复鞣 → 染色加脂 → 干燥定型 → 出厂鞣制签', "rules": rules_bundle()}


def appendix(drum_no: str) -> dict[str, Any]:
    """鞣革工序合账附页：三账集合引用 + 同码正式证码。"""
    from services.ledger3 import window
    return window(drum_no)


def inspect(drum_no: str) -> dict[str, Any]:
    """客商占验区：与合账附页同源同码，只认正式证码。"""
    from services.ledger3 import window
    view = window(drum_no)
    view["area"] = "客商占验区"
    return view


def archive(drum_no: str) -> dict[str, Any]:
    """有洞放证只读归档匣。"""
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM cert_issue_archive WHERE drum_no=? ORDER BY id DESC", (drum_no or "",)
        ).fetchall()
    items = []
    for r in rows:
        d = dict(r)
        d["readonly"] = bool(d.get("readonly"))
        d["external_release"] = bool(d.get("external_release"))
        items.append(d)
    return {"drum_no": drum_no, "items": items}


def hides_board() -> dict[str, Any]:
    """收皮台完工徽：三账不齐禁刷假完工徽。"""
    from services.ledger3 import ledger_report
    with connect() as conn:
        hides = conn.execute("SELECT * FROM raw_hide ORDER BY id DESC").fetchall()
        drums = conn.execute(
            "SELECT drum_no, hide_lot FROM tan_drum ORDER BY id DESC"
        ).fetchall()
    lot_to_drum: dict[str, str] = {}
    for d in drums:
        lot_to_drum.setdefault(str(d["hide_lot"]), str(d["drum_no"]))
    items = []
    for h in hides:
        row = dict(h)
        drum_no = lot_to_drum.get(str(row.get("hide_lot")))
        report = ledger_report(drum_no) if drum_no else {
            "green": False,
            "holes": ["未找到对应鞣制转鼓/三账引用"],
            "ledgers": {},
        }
        items.append(
            {
                "hide_lot": row.get("hide_lot"),
                "drum_no": drum_no,
                "complete_badge": bool(report["green"]),
                "holes": list(report["holes"]),
            }
        )
    return {"items": items}

