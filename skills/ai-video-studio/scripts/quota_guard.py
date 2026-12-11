#!/usr/bin/env python3
"""AI 制片额度查询与预算熔断守卫（status/check 只读；record/sync 写入 budget.json）。"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

EXIT_OK = 0
EXIT_BUDGET_EXCEEDED = 2
EXIT_API_ERROR = 3


def load_budget(path: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"找不到预算配置文件: {path}")
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_budget(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def query_gcp_bigquery_spend(account: dict, billing_month: str) -> dict:
    """Query current-month net spend from official GCP Cloud Billing BigQuery Export via `bq` CLI."""
    if shutil.which("bq") is None:
        return {
            "ok": False,
            "error": "未找到 `bq` CLI（Google Cloud SDK），无法查询 GCP Billing Export，请安装 gcloud SDK 或改用 mode='ledger'。",
        }

    table = account.get("gcp_billing_bq_table", "").strip()
    if not table or not re.fullmatch(r"[A-Za-z0-9_.\-]+", table):
        return {
            "ok": False,
            "error": "未配置合法的 gcp_billing_bq_table（格式: project.dataset.table）。",
        }

    invoice_month = billing_month.replace("-", "")
    if not re.fullmatch(r"\d{6}", invoice_month):
        invoice_month = datetime.now(timezone.utc).strftime("%Y%m")

    sql = (
        f"SELECT COALESCE(SUM(cost), 0) AS gross_cost "
        f"FROM `{table}` WHERE invoice.month = '{invoice_month}'"
    )
    try:
        res = subprocess.run(
            ["bq", "query", "--use_legacy_sql=false", "--format=json", sql],
            capture_output=True,
            text=True,
            check=True,
            timeout=20,
        )
        rows = json.loads(res.stdout or "[]")
        gross_cost = float(rows[0].get("gross_cost", 0.0)) if rows else 0.0
        allowance = float(account.get("monthly_allowance", account.get("budget_limit", 0.0)))
        remaining = round(max(0.0, allowance - gross_cost), 4)
        return {"ok": True, "remaining": remaining, "month_spent": round(gross_cost, 4)}
    except Exception as e:
        return {"ok": False, "error": f"GCP BigQuery 账单查询失败: {e}"}


def get_account_status(account: dict, billing_month: str) -> dict:
    mode = account.get("mode", "ledger")
    unit = account.get("unit", "usd")
    spent = float(account.get("spent_in_project", 0.0))
    limit = float(account.get("budget_limit", 0.0))
    budget_left = round(limit - spent, 4)

    if mode == "gcp_bigquery":
        res = query_gcp_bigquery_spend(account, billing_month)
        if not res["ok"]:
            return {
                "id": account["id"],
                "name": account.get("name", account["id"]),
                "mode": mode,
                "unit": unit,
                "ok": False,
                "error": res["error"],
                "spent_in_project": spent,
                "budget_limit": limit,
                "budget_left": budget_left,
                "account_remaining": None,
            }
        acct_rem = res["remaining"]
    else:
        initial = float(account.get("initial_balance", 0.0))
        acct_rem = round(initial - spent, 4)

    effective_rem = min(acct_rem, budget_left) if limit > 0 else acct_rem
    used_pct = round((spent / limit) * 100, 1) if limit > 0 else 0.0
    return {
        "id": account["id"],
        "name": account.get("name", account["id"]),
        "mode": mode,
        "unit": unit,
        "ok": True,
        "spent_in_project": spent,
        "budget_limit": limit,
        "budget_left": budget_left,
        "account_remaining": acct_rem,
        "effective_remaining": round(effective_rem, 4),
        "used_pct": used_pct,
    }


def cmd_status(args) -> int:
    data = load_budget(Path(args.file))
    warn_pct = float(data.get("warn_threshold_pct", 80))
    month = data.get("billing_month", datetime.now(timezone.utc).strftime("%Y-%m"))
    print(f"=== 项目预算状态 ({data.get('project', 'UNKNOWN')} | 账期 {month}) ===")
    has_err = False
    for acct in data.get("accounts", []):
        if acct.get("enabled", True) is False:
            continue
        st = get_account_status(acct, month)
        if not st["ok"]:
            has_err = True
            print(f"[ERROR] {st['id']} ({st['name']}): {st['error']}")
            continue
        flag = "OK"
        if st["effective_remaining"] <= 0:
            flag = "EXCEEDED"
        elif st["used_pct"] >= warn_pct:
            flag = "WARN"
        print(
            f"[{flag}] {st['id']} ({st['mode']}) | "
            f"本项目已用: {st['spent_in_project']}/{st['budget_limit']} {st['unit']} ({st['used_pct']}%) | "
            f"账户剩余: {st['account_remaining']} {st['unit']} | "
            f"当前可用上限: {st['effective_remaining']} {st['unit']}"
        )
    return EXIT_API_ERROR if has_err else EXIT_OK


def cmd_check(args) -> int:
    data = load_budget(Path(args.file))
    hard_stop = bool(data.get("hard_stop", True))
    warn_pct = float(data.get("warn_threshold_pct", 80))
    month = data.get("billing_month", datetime.now(timezone.utc).strftime("%Y-%m"))
    est = float(args.estimated)

    target = next((a for a in data.get("accounts", []) if a["id"] == args.account), None)
    if target is None:
        print(f"[ABORT] 未找到账户配置: {args.account}", file=sys.stderr)
        return EXIT_BUDGET_EXCEEDED

    if target.get("enabled", True) is False:
        print(f"[ABORT] 账户 {args.account} 当前处于禁用状态 (enabled=false)。", file=sys.stderr)
        return EXIT_BUDGET_EXCEEDED

    st = get_account_status(target, month)
    if not st["ok"]:
        print(f"[ABORT] 无法确认余额，按安全策略主动中断: {st['error']}", file=sys.stderr)
        return EXIT_API_ERROR

    unit = st["unit"]
    if est > st["effective_remaining"]:
        print(
            f"[ABORT] 额度不足，触发主动中断！账户={st['id']} | "
            f"本次预估={est} {unit} > 当前可用={st['effective_remaining']} {unit} "
            f"(项目剩余预算={st['budget_left']} {unit}, 账户余额={st['account_remaining']} {unit})",
            file=sys.stderr,
        )
        return EXIT_BUDGET_EXCEEDED if hard_stop else EXIT_OK

    projected_pct = (
        round(((st["spent_in_project"] + est) / st["budget_limit"]) * 100, 1)
        if st["budget_limit"] > 0
        else 0.0
    )
    if projected_pct >= warn_pct:
        print(
            f"[WARN] 本次执行后项目预算使用率将达到 {projected_pct}% "
            f"(>= {warn_pct}% 告警线)，请注意控制生成次数。"
        )
    print(
        f"[PASS] 额度校验通过 | 账户={st['id']} | 本次预估={est} {unit} | "
        f"执行后预计剩余={round(st['effective_remaining'] - est, 4)} {unit}"
    )
    return EXIT_OK


def cmd_record(args) -> int:
    path = Path(args.file)
    data = load_budget(path)
    target = next((a for a in data.get("accounts", []) if a["id"] == args.account), None)
    if target is None:
        print(f"[ERROR] 未找到账户配置: {args.account}", file=sys.stderr)
        return EXIT_BUDGET_EXCEEDED

    cost = float(args.cost)
    target["spent_in_project"] = round(float(target.get("spent_in_project", 0.0)) + cost, 4)
    data.setdefault("ledger", []).append({
        "ts": datetime.now(timezone.utc).isoformat(),
        "account": args.account,
        "cost": cost,
        "unit": target.get("unit", "usd"),
        "note": args.note,
    })
    save_budget(path, data)
    print(
        f"[RECORDED] {args.account} +{cost} {target.get('unit', 'usd')} "
        f"(本项目累计: {target['spent_in_project']} / {target.get('budget_limit', 0)})"
    )
    return EXIT_OK


def cmd_sync(args) -> int:
    path = Path(args.file)
    data = load_budget(path)
    target = next((a for a in data.get("accounts", []) if a["id"] == args.account), None)
    if target is None:
        print(f"[ERROR] 未找到账户配置: {args.account}", file=sys.stderr)
        return EXIT_BUDGET_EXCEEDED

    spent = float(target.get("spent_in_project", 0.0))
    new_remaining = float(args.remaining)
    target["initial_balance"] = round(new_remaining + spent, 4)
    save_budget(path, data)
    print(
        f"[SYNCED] {args.account} 当前账户剩余额度已校准为 {new_remaining} {target.get('unit', 'usd')}"
    )
    return EXIT_OK


def main() -> int:
    parser = argparse.ArgumentParser(description="AI 制片额度查询与预算熔断守卫")
    parser.add_argument("--project-dir", default=".", help="视频项目目录（默认当前目录）")
    parser.add_argument("--file", default=None, help="自定义预算配置文件路径（优先级高于 --project-dir）")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("status", help="查看项目各通道预算与剩余额度状态")

    p_check = sub.add_parser("check", help="执行前额度预检，超额则返回非零退出码触发中断")
    p_check.add_argument("--account", required=True, help="账户 ID（如 subscription_credits 或 api_usd）")
    p_check.add_argument("--estimated", type=float, required=True, help="本次操作预估消耗")

    p_rec = sub.add_parser("record", help="记录一次已发生的额度消耗")
    p_rec.add_argument("--account", required=True, help="账户 ID")
    p_rec.add_argument("--cost", type=float, required=True, help="实际消耗数值")
    p_rec.add_argument("--note", default="", help="用途备注（如 shot_01 1080p 视频）")

    p_sync = sub.add_parser("sync", help="手工校准当前账户剩余额度")
    p_sync.add_argument("--account", required=True, help="账户 ID")
    p_sync.add_argument("--remaining", type=float, required=True, help="控制台/页面看到的当前真实剩余额度")

    args = parser.parse_args()
    if not args.file:
        args.file = str(Path(args.project_dir) / "budget.json")
    if args.command == "status":
        return cmd_status(args)
    if args.command == "check":
        return cmd_check(args)
    if args.command == "record":
        return cmd_record(args)
    if args.command == "sync":
        return cmd_sync(args)
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
