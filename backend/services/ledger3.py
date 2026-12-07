# -*- coding: utf-8 -*-
"""三账同源联查：铬滴定 / 复鞣渗透 / 烘干含水。

三张账本跨表读取，放证、签章终审、合账附页、客商占验、收皮台完工徽
均只认这里的一份判定，避免各页各说各话。
"""
from __future__ import annotations

from typing import Any

from db import connect

# 账目已完结的状态；试/草稿/失败/进行中等一律不算齐套。
COMPLETE_STATUS = {"已完成", "已封", "正式", "已签发"}

CHROME_MIN = 0.1      # 铬滴定值为空槽（0/空）不算记账
PENETRATION_MIN = 0.1  # 复鞣渗透值空槽不算记账
MOISTURE_MAX = 12.0   # 烘干含水上限（%），超限即洞


def _num(value) -> float | None:
    try:
        if value in (None, ""):
            return None
        return float(value)
    except (TypeError, ValueError):
        # 脏数据按空槽处理
        return None


def _last(conn, table: str, key_col: str, key: str):
    return conn.execute(
        f"SELECT * FROM {table} WHERE {key_col}=? ORDER BY id DESC LIMIT 1", (key,)
    ).fetchone()


def ledger_report(drum_no: str, conn=None) -> dict[str, Any]:
    """返回三账判定 + 洞项。drum_no 即皮卷在转鼓段的引用键。"""
    drum_no = (drum_no or "").strip()
    own = conn is None
    if own:
        conn = connect()
    try:
        chrome_row = _last(conn, "tan_drum", "drum_no", drum_no) if drum_no else None
        neut_row = _last(conn, "neutral_retan", "drum_no", drum_no) if drum_no else None
        dry_row = _last(conn, "dry_set", "drum_no", drum_no) if drum_no else None

        holes: list[str] = []

        chrome_val = _num(chrome_row["chrome_pct"]) if chrome_row else None
        chrome_ok = bool(
            chrome_row
            and chrome_val is not None
            and chrome_val >= CHROME_MIN
            and str(chrome_row["status"]) in COMPLETE_STATUS
        )
        if not chrome_row:
            holes.append(f"铬滴定账缺账（drum_no={drum_no or '未给'}）")
        elif chrome_val is None or chrome_val < CHROME_MIN:
            holes.append(f"铬滴定账空槽（drum_no={drum_no}）")
        elif str(chrome_row["status"]) not in COMPLETE_STATUS:
            holes.append(f"铬滴定账未完结（drum_no={drum_no} · {chrome_row['status']}）")

        pen_val = _num(neut_row["retan_pct"]) if neut_row else None
        pen_ok = bool(
            neut_row
            and pen_val is not None
            and pen_val >= PENETRATION_MIN
            and str(neut_row["status"]) in COMPLETE_STATUS
        )
        if not neut_row:
            holes.append(f"复鞣渗透账缺账（drum_no={drum_no or '未给'}）")
        elif pen_val is None or pen_val < PENETRATION_MIN:
            holes.append(f"复鞣渗透账空槽（drum_no={drum_no}）")
        elif str(neut_row["status"]) not in COMPLETE_STATUS:
            holes.append(f"复鞣渗透账未完结（drum_no={drum_no} · {neut_row['status']}）")

        moist_val = _num(dry_row["moisture_pct"]) if dry_row else None
        moist_ok = bool(
            dry_row
            and moist_val is not None
            and moist_val <= MOISTURE_MAX
            and str(dry_row["status"]) in COMPLETE_STATUS
        )
        if not dry_row:
            holes.append(f"烘干含水账缺账（drum_no={drum_no or '未给'}）")
        elif moist_val is None or moist_val > MOISTURE_MAX:
            holes.append(f"烘干含水账超限（drum_no={drum_no} · {moist_val}%>{MOISTURE_MAX}%）")
        elif str(dry_row["status"]) not in COMPLETE_STATUS:
            holes.append(f"烘干含水账未完结（drum_no={drum_no} · {dry_row['status']}）")

        return {
            "drum_no": drum_no,
            "green": chrome_ok and pen_ok and moist_ok,
            "holes": holes,
            "ledgers": {
                "chrome": {
                    "ok": chrome_ok,
                    "value": chrome_val,
                    "row_id": int(chrome_row["id"]) if chrome_row else None,
                    "detail": "铬滴定账" + ("齐" if chrome_ok else "有洞"),
                },
                "penetration": {
                    "ok": pen_ok,
                    "value": pen_val,
                    "row_id": int(neut_row["id"]) if neut_row else None,
                    "detail": "复鞣渗透账" + ("齐" if pen_ok else "有洞"),
                },
                "moisture": {
                    "ok": moist_ok,
                    "value": moist_val,
                    "row_id": int(dry_row["id"]) if dry_row else None,
                    "detail": "烘干含水账" + ("齐" if moist_ok else "有洞"),
                },
            },
        }
    finally:
        if own:
            conn.close()


def cert_code_for(drum_no: str, conn=None) -> str | None:
    own = conn is None
    if own:
        conn = connect()
    try:
        row = conn.execute(
            "SELECT cert_code FROM tan_cert WHERE drum_no=? AND cert_code IS NOT NULL "
            "ORDER BY id DESC LIMIT 1",
            (drum_no,),
        ).fetchone()
        return str(row["cert_code"]) if row and row["cert_code"] else None
    finally:
        if own:
            conn.close()


def window(drum_no: str) -> dict[str, Any]:
    """合账附页 / 客商占验区共用视图：三账 + 正式证码。"""
    report = ledger_report(drum_no)
    code = cert_code_for(drum_no)
    release = bool(report["green"] and code)
    return {
        "drum_no": report["drum_no"],
        "ledgers": report["ledgers"],
        "holes": report["holes"],
        "green": report["green"],
        "cert_code": code,
        "external_release": release,
    }
