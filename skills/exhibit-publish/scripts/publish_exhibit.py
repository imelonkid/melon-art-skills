#!/usr/bin/env python3
"""通用 AI 展品一键上架脚本（脱离特定 Agent 运行环境）。

适用对象：Antigravity、Codex、Claude Code、Cursor 或人工终端（纯 Python 3 标准库，零第三方依赖）。

完整流水线：
  1. 生产构建与共享运行时导出：pnpm typecheck && pnpm build && pnpm run export:vendor
  2. 展品组件契约体检：调用同目录 exhibit_audit.py audit（退出码必须为 0）
  3. 不可变版本冲突检查：核对对象存储目标版本与 Admin MCP 当前 live/ETag 状态
  4. 共享依赖增量上传：对 works/_shared/vendor/... 逐文件 HEAD 去重补传，并对 vendor-manifest.json 做并集合并
  5. 展品产物上传与核验：上传 dist/ 至 works/<id>/<version>/，并做匿名 HEAD + CORS 核验
  6. Admin MCP 写草稿与服务端预检：Streamable HTTP JSON-RPC 2.0 调用 upsert_work_draft + preflight_work
     （严格只写草稿，绝不自动触发 publish；最终发布留给人工在后台核对预览后确认）

环境变量约定（通过 shell env、加密环境变量管理器或 --env-file / .env.local 注入）：
  OSS_BUCKET               目标对象存储桶名（或 --bucket）
  OSS_ENDPOINT             目标对象存储端点，如 oss-cn-beijing.aliyuncs.com（或 --endpoint）
  OSS_ACCESS_KEY_ID        对象存储写入子账号 AccessKey ID
  OSS_ACCESS_KEY_SECRET    对象存储写入子账号 AccessKey Secret
  EXHIBIT_CORS_ORIGIN      可选：匿名回读校验携带的 Origin（如 https://gallery.example.com）
  EXHIBIT_ADMIN_MCP_URL    展馆 Admin MCP Streamable HTTP 地址
  EXHIBIT_ADMIN_MCP_TOKEN  展馆 Admin MCP Bearer Token / PAT（含或不含 "Bearer " 前缀均可）

常用示例：
  # 预演全流程（构建 + 体检 + 冲突检测 + 增量上传计划，不写对象存储与草稿）
  zsh -lic 'python3 <skill_dir>/scripts/publish_exhibit.py --dir ./my-exhibit --dry-run'

  # 正式上传并写入双语草稿 + 服务端预检
  zsh -lic 'python3 <skill_dir>/scripts/publish_exhibit.py --dir ./my-exhibit'

  # 仅覆盖尚未正式上线（非 live）的同版本草稿目录
  zsh -lic 'python3 <skill_dir>/scripts/publish_exhibit.py --dir ./my-exhibit --allow-overwrite-draft'
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import http.client
import json
import mimetypes
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from email.utils import formatdate
from pathlib import Path
from typing import Any

DEFAULT_PREFIX = "works"
IMMUTABLE_CACHE_CONTROL = "public, max-age=2592000"
MANIFEST_CACHE_CONTROL = "public, max-age=300"

EXTRA_MIME = {
    ".webp": "image/webp",
    ".mp4": "video/mp4",
    ".m4a": "audio/mp4",
    ".mp3": "audio/mpeg",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".svg": "image/svg+xml",
    ".json": "application/json",
    ".js": "text/javascript",
    ".mjs": "text/javascript",
    ".css": "text/css",
    ".html": "text/html",
    ".glb": "model/gltf-binary",
    ".gltf": "model/gltf+json",
    ".ktx2": "image/ktx2",
    ".wasm": "application/wasm",
}


def guess_mime(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in EXTRA_MIME:
        return EXTRA_MIME[ext]
    mime, _ = mimetypes.guess_type(str(path))
    return mime or "application/octet-stream"


def load_dotenv(path: Path) -> dict[str, str]:
    loaded: dict[str, str] = {}
    if not path.is_file():
        return loaded
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        if "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
        if key:
            loaded[key] = val
    return loaded


def get_env(env: dict[str, str], *names: str) -> str:
    for name in names:
        val = env.get(name, "").strip()
        if val:
            return val
    return ""


def load_mcp_from_config(cfg_path: Path, server_name: str) -> tuple[str, str]:
    if not cfg_path.is_file():
        return "", ""
    try:
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        servers = data.get("mcpServers", {})
        srv = servers.get(server_name, {}) if server_name else (next(iter(servers.values()), {}) if len(servers) == 1 else {})
        url = str(srv.get("url", "")).strip()
        auth = str(srv.get("headers", {}).get("Authorization", "")).strip()
        return url, auth
    except Exception:
        return "", ""


def run_cmd(cmd: list[str], cwd: Path, label: str) -> None:
    print(f"▸ {label}: {' '.join(cmd)}")
    proc = subprocess.run(cmd, cwd=str(cwd))
    if proc.returncode != 0:
        raise SystemExit(f"✗ {label} 失败（退出码 {proc.returncode}）")


def oss_head(host: str, key: str, origin: str = "") -> tuple[int, dict[str, str]]:
    conn = http.client.HTTPSConnection(host, timeout=30)
    try:
        headers = {"Origin": origin} if origin else {}
        conn.request("HEAD", "/" + key, headers=headers)
        resp = conn.getresponse()
        resp.read()
        hdrs = {k.lower(): v for k, v in resp.getheaders()}
        return resp.status, hdrs
    finally:
        conn.close()


def oss_get(host: str, key: str) -> tuple[int, bytes]:
    conn = http.client.HTTPSConnection(host, timeout=30)
    try:
        conn.request("GET", "/" + key)
        resp = conn.getresponse()
        body = resp.read()
        return resp.status, body
    finally:
        conn.close()


def oss_put(
    *,
    host: str,
    bucket: str,
    key: str,
    data: bytes,
    content_type: str,
    cache_control: str,
    ak: str,
    sk: str,
) -> tuple[int, str, str]:
    date = formatdate(usegmt=True)
    canonical = f"PUT\n\n{content_type}\n{date}\n/{bucket}/{key}".encode("utf-8")
    sig = base64.b64encode(hmac.digest(sk.encode("utf-8"), canonical, "sha1")).decode("ascii")
    headers = {
        "Content-Type": content_type,
        "Cache-Control": cache_control,
        "Content-Length": str(len(data)),
        "Date": date,
        "Authorization": f"OSS {ak}:{sig}",
    }
    conn = http.client.HTTPSConnection(host, timeout=120)
    try:
        conn.request("PUT", "/" + key, data, headers)
        resp = conn.getresponse()
        req_id = resp.getheader("x-oss-request-id", "-")
        err_body = resp.read().decode("utf-8", errors="replace") if resp.status != 200 else ""
        return resp.status, req_id, err_body
    finally:
        conn.close()


def merge_vendor_manifests(remote: Any, local: Any) -> dict[str, Any]:
    """将本地 vendor-manifest.json 并集合并到线上已有 manifest 中，避免覆盖其他展品依赖的共享模块。"""
    if not isinstance(remote, dict):
        return local if isinstance(local, dict) else {}
    if not isinstance(local, dict):
        return remote

    merged: dict[str, Any] = json.loads(json.dumps(remote))
    for k, v in local.items():
        if k == "files" and isinstance(v, list) and isinstance(merged.get("files"), list):
            by_key: dict[str, Any] = {}
            order: list[str] = []
            for item in merged["files"] + v:
                if isinstance(item, dict):
                    ident = str(item.get("path") or item.get("file") or json.dumps(item, sort_keys=True))
                else:
                    ident = str(item)
                if ident not in by_key:
                    order.append(ident)
                by_key[ident] = item
            merged["files"] = [by_key[ident] for ident in sorted(order)]
        elif k == "packages" and isinstance(v, dict) and isinstance(merged.get("packages"), dict):
            pkgs = dict(merged["packages"])
            for pkg_name, pkg_val in v.items():
                if isinstance(pkg_val, dict) and isinstance(pkgs.get(pkg_name), dict):
                    pkgs[pkg_name] = {**pkgs[pkg_name], **pkg_val}
                else:
                    pkgs[pkg_name] = pkg_val
            merged["packages"] = pkgs
        elif isinstance(v, dict) and isinstance(merged.get(k), dict):
            merged[k] = {**merged[k], **v}
        else:
            merged[k] = v
    return merged


def call_mcp(url: str, token: str, req_id: int, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    auth_header = token if token.lower().startswith("bearer ") else f"Bearer {token}"
    payload = json.dumps(
        {
            "jsonrpc": "2.0",
            "id": req_id,
            "method": "tools/call",
            "params": {"name": tool_name, "arguments": arguments},
        }
    ).encode("utf-8")

    # 显式绕过本机 HTTP 代理（ProxyHandler({})），避免内网域名走本地代理触发 SSL EOF
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": auth_header,
        },
        method="POST",
    )
    try:
        with opener.open(req, timeout=30) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise SystemExit(f"✗ Admin MCP HTTP {exc.code}（{tool_name}）：{body[:300]}") from exc
    except Exception as exc:
        raise SystemExit(f"✗ Admin MCP 请求失败（{tool_name}）：{exc}") from exc

    if "error" in raw and raw["error"]:
        raise SystemExit(f"✗ Admin MCP JSON-RPC 错误（{tool_name}）：{json.dumps(raw['error'], ensure_ascii=False)}")

    result = raw.get("result", {})
    structured = result.get("structuredContent")
    if isinstance(structured, dict):
        return structured
    return result if isinstance(result, dict) else {"raw": raw}


def collect_files(root: Path) -> list[tuple[Path, str]]:
    if not root.is_dir():
        return []
    out: list[tuple[Path, str]] = []
    for p in sorted(root.rglob("*")):
        if p.is_file() and not p.name.startswith("."):
            out.append((p, p.relative_to(root).as_posix()))
    return out


def main(argv: list[str] | None = None) -> int:
    script_dir = Path(__file__).resolve().parent
    default_audit_script = script_dir / "exhibit_audit.py"

    ap = argparse.ArgumentParser(description="通用 AI 展品一键上架脚本（构建 → 体检 → OSS 增量上传 → Admin MCP 草稿）")
    ap.add_argument("--dir", required=True, help="目标展品源码目录路径")
    ap.add_argument("--env-file", type=Path, help="可选：显式指定 .env 文件路径（默认自动尝试展品目录及上级目录 .env.local）")
    ap.add_argument("--bucket", help="对象存储桶名（默认读 OSS_BUCKET）")
    ap.add_argument("--endpoint", help="对象存储地域端点，如 oss-cn-beijing.aliyuncs.com（默认读 OSS_ENDPOINT）")
    ap.add_argument("--prefix", default=DEFAULT_PREFIX, help=f"对象存储顶级前缀（默认 {DEFAULT_PREFIX}）")
    ap.add_argument("--origin", help="CORS 校验 Origin（默认读 EXHIBIT_CORS_ORIGIN）")
    ap.add_argument("--mcp-config", type=Path, help="可选：从标准 mcp_config.json 读取 Admin MCP 地址与鉴权头")
    ap.add_argument("--mcp-server", default="", help="配合 --mcp-config 指定的 server 名称")
    ap.add_argument("--audit-script", type=Path, default=default_audit_script, help="exhibit_audit.py 路径（默认同目录）")
    ap.add_argument("--skip-build", action="store_true", help="跳过 pnpm typecheck / build / export:vendor")
    ap.add_argument("--skip-audit", action="store_true", help="跳过 exhibit_audit.py 契约体检（不推荐）")
    ap.add_argument("--skip-oss", action="store_true", help="跳过对象存储上传与核验")
    ap.add_argument("--skip-mcp", action="store_true", help="跳过 Admin MCP 草稿写入与 preflight")
    ap.add_argument("--force-vendor", action="store_true", help="强制重传全部 _shared/vendor 文件（默认增量跳过已存在文件）")
    ap.add_argument(
        "--allow-overwrite-draft",
        action="store_true",
        help="允许覆盖对象存储上尚未正式上线（非 live）的同版本草稿目录",
    )
    ap.add_argument("--dry-run", action="store_true", help="预演模式：执行构建/体检/冲突检查并打印上传计划，不写对象存储与草稿")
    args = ap.parse_args(argv)

    exhibit_dir = Path(args.dir).expanduser().resolve()
    if not exhibit_dir.is_dir():
        raise SystemExit(f"✗ 展品目录不存在：{exhibit_dir}")

    exhibit_json_path = exhibit_dir / "exhibit.json"
    if not exhibit_json_path.is_file():
        raise SystemExit(f"✗ 缺少展品清单：{exhibit_json_path}")

    # 合并环境变量：进程 env 优先，其次 --env-file / 展品目录及上级 .env.local
    env = dict(os.environ)
    dotenv_candidates = [exhibit_dir / ".env.local", exhibit_dir.parent / ".env.local"]
    if args.env_file:
        dotenv_candidates.insert(0, args.env_file.expanduser())
    for df in dotenv_candidates:
        for k, v in load_dotenv(df).items():
            env.setdefault(k, v)

    # 1. 构建与导出共享运行时
    pkg_json_path = exhibit_dir / "package.json"
    pkg_scripts: dict[str, Any] = {}
    if pkg_json_path.is_file():
        pkg_scripts = json.loads(pkg_json_path.read_text(encoding="utf-8")).get("scripts", {})

    if not args.skip_build:
        if "typecheck" in pkg_scripts:
            run_cmd(["pnpm", "typecheck"], exhibit_dir, "类型检查")
        if "build" in pkg_scripts:
            run_cmd(["pnpm", "build"], exhibit_dir, "生产构建")
        if "export:vendor" in pkg_scripts:
            run_cmd(["pnpm", "run", "export:vendor"], exhibit_dir, "导出共享运行时")

    # 2. 展品契约体检
    if not args.skip_audit:
        audit_script = args.audit_script.expanduser()
        if not audit_script.is_file():
            raise SystemExit(f"✗ 未找到 exhibit_audit.py：{audit_script}")
        print(f"▸ 组件契约体检：{audit_script.name}")
        proc = subprocess.run(
            [sys.executable, str(audit_script), "audit", "--src", str(exhibit_dir), "--json"],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            print(proc.stdout)
            print(proc.stderr, file=sys.stderr)
            raise SystemExit(f"✗ exhibit_audit.py 体检未通过（退出码 {proc.returncode}）")
        audit_res = json.loads(proc.stdout)
        print(
            f"  ✓ status={audit_res.get('status')} | errors={len(audit_res.get('errors', []))} "
            f"| warnings={len(audit_res.get('warnings', []))}"
        )

    exhibit_json = json.loads(exhibit_json_path.read_text(encoding="utf-8"))
    work_id = str(exhibit_json.get("id", "")).strip()
    version = str(exhibit_json.get("version", "")).strip()
    if not work_id or not version:
        raise SystemExit("✗ exhibit.json 缺少 id 或 version 字段")
    if not re.fullmatch(r"v\d+\.\d+\.\d+", version):
        raise SystemExit(f"✗ exhibit.json 的 version 需符合 vX.Y.Z 格式，当前为：{version}")

    dist_dir = exhibit_dir / "dist"
    vendor_dir = exhibit_dir / "dist-vendor"
    dist_files = collect_files(dist_dir)
    if not dist_files:
        raise SystemExit(f"✗ 构建产物目录为空：{dist_dir}")
    vendor_files = collect_files(vendor_dir)

    print(f"\n▸ 目标展品：{work_id} @ {version}（dist {len(dist_files)} 文件，vendor {len(vendor_files)} 文件）")

    # 读取 Admin MCP 配置（用于版本冲突探测 & 草稿写入）
    mcp_url = get_env(env, "EXHIBIT_ADMIN_MCP_URL")
    mcp_token = get_env(env, "EXHIBIT_ADMIN_MCP_TOKEN")
    mcp_source = "环境变量 EXHIBIT_ADMIN_MCP_URL / EXHIBIT_ADMIN_MCP_TOKEN"
    if (not mcp_url or not mcp_token) and args.mcp_config:
        cfg_url, cfg_auth = load_mcp_from_config(args.mcp_config.expanduser(), args.mcp_server)
        if not mcp_url and cfg_url:
            mcp_url = cfg_url
        if not mcp_token and cfg_auth:
            mcp_token = cfg_auth
        if mcp_url and mcp_token:
            mcp_source = f"--mcp-config ({args.mcp_config.name})"

    existing_etag: str | None = None
    live_entry_url = ""
    if not args.skip_mcp:
        if not mcp_url or not mcp_token:
            raise SystemExit(
                "✗ 缺少 Admin MCP 配置，请设置环境变量 EXHIBIT_ADMIN_MCP_URL 与 EXHIBIT_ADMIN_MCP_TOKEN"
                "（或通过 --mcp-config 指定配置文件，或追加 --skip-mcp 仅执行对象存储同步）"
            )
        print(f"▸ Admin MCP 凭据来源：{mcp_source}")
        existing_live = call_mcp(mcp_url, mcp_token, 1, "get_work", {"id": work_id, "target": "live"})
        if not existing_live.get("error"):
            live_work = existing_live.get("work", {})
            live_entry_url = str(live_work.get("renderer", {}).get("entry", ""))
        existing_draft = call_mcp(mcp_url, mcp_token, 2, "get_work", {"id": work_id, "target": "draft"})
        if not existing_draft.get("error"):
            existing_etag = str(existing_draft.get("etag", "")).strip() or None
            print(f"  ✓ 检测到已有作品记录（etag={existing_etag or 'none'}，live={bool(live_entry_url)}）")
        else:
            print("  ✓ 首次上架该展品（后台尚无记录）")

    # 3 & 4 & 5. 对象存储冲突检查 + 增量共享依赖 + 展品上传
    prefix = args.prefix.strip("/")
    if not args.skip_oss:
        bucket = (args.bucket or get_env(env, "OSS_BUCKET")).strip()
        endpoint = (args.endpoint or get_env(env, "OSS_ENDPOINT")).strip()
        cors_origin = (args.origin or get_env(env, "EXHIBIT_CORS_ORIGIN")).strip()
        if not bucket or not endpoint:
            raise SystemExit(
                "✗ 缺少对象存储目标配置，请通过环境变量 OSS_BUCKET / OSS_ENDPOINT（或 --bucket / --endpoint）指定"
            )
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]+", bucket):
            raise SystemExit(f"✗ 无效对象存储桶名：{bucket}")
        if not re.fullmatch(r"[a-z0-9][a-z0-9.-]+\.[a-z]{2,}", endpoint):
            raise SystemExit(f"✗ 无效对象存储端点：{endpoint}")
        host = f"{bucket}.{endpoint}"

        # 不可变版本冲突检查
        remote_exhibit_key = f"{prefix}/{work_id}/{version}/exhibit.json"
        remote_status, _ = oss_head(host, remote_exhibit_key, cors_origin)
        is_version_live = f"/{work_id}/{version}/" in live_entry_url
        if is_version_live:
            raise SystemExit(
                f"✗ 版本冲突：{work_id} 的 {version} 已是线上 live 版本，禁止原地覆盖（30 天强缓存）。"
                f"请先在 exhibit.json 中递增版本号（如 patch/minor）再上架。"
            )
        if remote_status == 200 and not args.allow_overwrite_draft:
            msg = (
                f"⚠ 对象存储已存在 /{remote_exhibit_key}（非 live 草稿版本）。"
                f"如需覆盖未上线草稿请追加 --allow-overwrite-draft，否则请递增 exhibit.json 的 version。"
            )
            if args.dry_run:
                print(f"  {msg}")
            else:
                raise SystemExit(f"✗ {msg}")

        # 共享依赖增量计划
        vendor_upload_plan: list[tuple[str, bytes, str, str, str]] = []
        vendor_skipped = 0
        for p, rel in vendor_files:
            key = f"{prefix}/_shared/vendor/{rel}"
            if rel == "vendor-manifest.json":
                local_manifest = json.loads(p.read_text(encoding="utf-8"))
                st_get, remote_raw = oss_get(host, key)
                if st_get == 200:
                    remote_manifest = json.loads(remote_raw.decode("utf-8"))
                    merged = merge_vendor_manifests(remote_manifest, local_manifest)
                    merged_bytes = (json.dumps(merged, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
                    if hashlib.sha256(merged_bytes).digest() == hashlib.sha256(remote_raw).digest() and not args.force_vendor:
                        vendor_skipped += 1
                    else:
                        vendor_upload_plan.append((key, merged_bytes, "application/json", MANIFEST_CACHE_CONTROL, "union-merge"))
                else:
                    merged_bytes = (json.dumps(local_manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
                    vendor_upload_plan.append((key, merged_bytes, "application/json", MANIFEST_CACHE_CONTROL, "new"))
            else:
                data = p.read_bytes()
                if not args.force_vendor:
                    st_head, hdrs = oss_head(host, key, cors_origin)
                    if st_head == 200 and hdrs.get("content-length") == str(len(data)):
                        vendor_skipped += 1
                        continue
                vendor_upload_plan.append((key, data, guess_mime(p), IMMUTABLE_CACHE_CONTROL, "new"))

        dist_upload_plan: list[tuple[str, bytes, str, str]] = []
        for p, rel in dist_files:
            key = f"{prefix}/{work_id}/{version}/{rel}"
            dist_upload_plan.append((key, p.read_bytes(), guess_mime(p), IMMUTABLE_CACHE_CONTROL))

        print(
            f"\n▸ 对象存储上传计划（{host}）：\n"
            f"  - 共享依赖 _shared/vendor：待增量上传 {len(vendor_upload_plan)} 个，跳过已存在 {vendor_skipped} 个\n"
            f"  - 展品版本 {work_id}/{version}：待上传 {len(dist_upload_plan)} 个"
            f"（{sum(len(d) for _, d, _, _ in dist_upload_plan) / 1024:.1f} KB）"
        )
        for key, data, mime, _, mode in vendor_upload_plan:
            print(f"  [VENDOR:{mode:11s}] {len(data)/1024:7.1f} KB  {mime:18s}  /{key}")
        for key, data, mime, _ in dist_upload_plan:
            print(f"  [EXHIBIT]            {len(data)/1024:7.1f} KB  {mime:18s}  /{key}")

        if not args.dry_run:
            ak = get_env(env, "OSS_ACCESS_KEY_ID")
            sk = get_env(env, "OSS_ACCESS_KEY_SECRET")
            if not ak or not sk:
                raise SystemExit("✗ 缺少对象存储写入凭据，请设置环境变量 OSS_ACCESS_KEY_ID 与 OSS_ACCESS_KEY_SECRET")
            print("\n▸ 开始上传至对象存储...")
            for key, data, mime, cc, _ in vendor_upload_plan:
                st, req_id, err = oss_put(
                    host=host, bucket=bucket, key=key, data=data,
                    content_type=mime, cache_control=cc, ak=ak, sk=sk,
                )
                if st != 200:
                    raise SystemExit(f"✗ 上传失败 /{key}：HTTP {st} (Request ID {req_id})\n{err[:300]}")
                print(f"  ✓ /{key}")

            for key, data, mime, cc in dist_upload_plan:
                st, req_id, err = oss_put(
                    host=host, bucket=bucket, key=key, data=data,
                    content_type=mime, cache_control=cc, ak=ak, sk=sk,
                )
                if st != 200:
                    raise SystemExit(f"✗ 上传失败 /{key}：HTTP {st} (Request ID {req_id})\n{err[:300]}")
                print(f"  ✓ /{key}")

            print("\n▸ 匿名 HEAD 与 CORS 全量核验...")
            verify_keys = [k for k, _, _, _, _ in vendor_upload_plan] + [k for k, _, _, _ in dist_upload_plan]
            for key in verify_keys:
                st, hdrs = oss_head(host, key, cors_origin)
                acao = hdrs.get("access-control-allow-origin", "")
                if st != 200:
                    raise SystemExit(f"✗ 匿名回读失败 /{key}：HTTP {st}")
                if cors_origin and not acao:
                    raise SystemExit(f"✗ 缺少 CORS 响应头 /{key}（Origin={cors_origin}）")
            print(f"  ✓ 全部 {len(verify_keys)} 个对象匿名回读 HTTP 200" + (f" & CORS={cors_origin}" if cors_origin else ""))

    # 6. Admin MCP 写草稿 + 服务端预检
    if not args.skip_mcp:
        if args.dry_run:
            print(
                f"\n[DRY-RUN] 将通过 Admin MCP 调用 upsert_work_draft(id={work_id!r}, expectedEtag={existing_etag!r})"
                f" 与 preflight_work(id={work_id!r}, revision=0)"
            )
            return 0

        print("\n▸ 写入展馆双语草稿（upsert_work_draft）...")
        upsert_args: dict[str, Any] = {"id": work_id, "exhibitJson": exhibit_json}
        if existing_etag:
            upsert_args["expectedEtag"] = existing_etag
        upsert_res = call_mcp(mcp_url, mcp_token, 10, "upsert_work_draft", upsert_args)
        if upsert_res.get("error"):
            raise SystemExit(f"✗ 写入草稿被拒绝：{json.dumps(upsert_res, ensure_ascii=False)}")
        print(
            f"  ✓ action={upsert_res.get('action')} | etag={upsert_res.get('etag')} "
            f"| validationOk={upsert_res.get('validationOk')}"
        )

        print("▸ 执行服务端预检（preflight_work）...")
        pf_res = call_mcp(mcp_url, mcp_token, 11, "preflight_work", {"id": work_id, "revision": 0})
        if not pf_res.get("ok"):
            raise SystemExit(f"✗ 服务端 preflight 未通过：{json.dumps(pf_res, ensure_ascii=False, indent=2)}")
        print(f"  ✓ preflight ok=true（已核验 {len(pf_res.get('checkedUrls', []))} 个线上资源）")

        print("\n=== 上架草稿已就绪（请人工核对预览后在后台发布） ===")
        print(f"  草稿预览：{upsert_res.get('previewUrl', '-')}")
        print(f"  后台编辑：{upsert_res.get('adminEditUrl', '-')}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
