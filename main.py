"""
main.py
ATS CV Scanner — Entry point chính
Chạy: python main.py [--inbox <folder>] [--config <config.yaml>]
"""

import os
import sys
import argparse
from pathlib import Path
from datetime import datetime

import yaml
from dotenv import load_dotenv
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
from rich import box
from rich.text import Text

from cv_parser import parse_cv
from scorer import score_cv
from notifier import send_telegram, send_rejection_email
from file_manager import move_to_accepted, move_to_rejected, append_log_csv, append_log_json

load_dotenv()
console = Console()


# ─────────────────────────────────────────────
#  LOAD CONFIG
# ─────────────────────────────────────────────

def load_config(config_path: str) -> dict:
    with open(config_path, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    # Inject từ .env
    cfg["telegram"]["bot_token"] = os.getenv("TELEGRAM_BOT_TOKEN", cfg["telegram"].get("bot_token", ""))
    cfg["telegram"]["chat_id"] = os.getenv("TELEGRAM_CHAT_ID", cfg["telegram"].get("chat_id", ""))
    cfg["email"]["sender_email"] = os.getenv("EMAIL_SENDER", cfg["email"].get("sender_email", ""))
    cfg["email"]["sender_password"] = os.getenv("EMAIL_PASSWORD", cfg["email"].get("sender_password", ""))
    return cfg


# ─────────────────────────────────────────────
#  DISPLAY HELPERS
# ─────────────────────────────────────────────

def render_score_bar(score: float, max_score: float, width: int = 20) -> str:
    ratio = min(score / max_score, 1.0) if max_score > 0 else 0
    filled = int(ratio * width)
    return "█" * filled + "░" * (width - filled)


def print_cv_result(cv, result, index: int):
    status_icon = "✅ PASSED" if result.passed else "❌ REJECTED"
    color = "green" if result.passed else "red"

    bar = render_score_bar(result.total_score, result.max_score)
    score_str = f"{result.total_score:.1f}/{result.max_score:.0f} ({result.percentage:.0f}%)"

    table = Table(box=box.SIMPLE_HEAVY, show_header=False, padding=(0, 1))
    table.add_column("Key", style="dim cyan", width=18)
    table.add_column("Value", style="white")

    table.add_row("📄 File", cv.file_name)
    table.add_row("👤 Tên", cv.candidate_name or "—")
    table.add_row("📧 Email", cv.email or "—")
    table.add_row("📱 Phone", cv.phone or "—")
    table.add_row("📊 Score", f"[{bar}] {score_str}")
    table.add_row("🏷️ Keywords", ", ".join(result.top_matched[:6]) if result.top_matched else "—")

    # Chi tiết nhóm
    for g in result.groups:
        if g.matched:
            kws = ", ".join(g.matched[:4])
            label = g.name.replace("_", " ").title()
            table.add_row(f"  └ {label}", f"+{g.raw_score:.1f}pt  [{kws}]")

    console.print(Panel(
        table,
        title=f"[bold {color}][{index}] {status_icon}[/] — {cv.file_name}",
        border_style=color,
        padding=(0, 1)
    ))


def print_summary(stats: dict, total_time: float):
    console.print()
    summary = Table(title="📋 Tổng kết ATS Scan", box=box.ROUNDED, show_header=True, header_style="bold cyan")
    summary.add_column("Chỉ số", style="dim")
    summary.add_column("Kết quả", style="bold white", justify="right")

    summary.add_row("Tổng CV", str(stats["total"]))
    summary.add_row("✅ Accepted", f"[green]{stats['accepted']}[/green]")
    summary.add_row("❌ Rejected", f"[red]{stats['rejected']}[/red]")
    summary.add_row("📩 Parse errors", str(stats["errors"]))
    summary.add_row("📱 Telegram sent", str(stats["telegram"]))
    summary.add_row("📧 Email sent", str(stats["email"]))
    summary.add_row("⏱️  Thời gian", f"{total_time:.1f}s")

    if stats["total"] > 0:
        accept_rate = stats["accepted"] / stats["total"] * 100
        summary.add_row("🎯 Pass rate", f"{accept_rate:.0f}%")

    console.print(summary)


# ─────────────────────────────────────────────
#  MAIN SCAN LOOP
# ─────────────────────────────────────────────

def scan_inbox(inbox_dir: str, cfg: dict):
    supported_exts = {".pdf", ".docx", ".doc"}
    cv_files = [
        f for f in Path(inbox_dir).iterdir()
        if f.is_file() and f.suffix.lower() in supported_exts
    ]

    if not cv_files:
        console.print(f"[yellow]⚠️  Không tìm thấy CV nào trong '{inbox_dir}'[/yellow]")
        console.print("Thêm file .pdf hoặc .docx vào thư mục inbox rồi chạy lại.")
        return

    console.print(Panel(
        f"[bold cyan]ATS CV SCANNER[/bold cyan]\n"
        f"Job: [white]{cfg['job']['title']}[/white] — {cfg['job']['company']}\n"
        f"Inbox: [dim]{inbox_dir}[/dim]  |  [white]{len(cv_files)} CVs[/white] tìm thấy\n"
        f"Ngưỡng pass: [bold yellow]{cfg['scoring']['accept_threshold']} điểm[/bold yellow]",
        border_style="cyan",
        padding=(1, 2)
    ))
    console.print()

    start_time = datetime.now()
    stats = {"total": 0, "accepted": 0, "rejected": 0, "errors": 0, "telegram": 0, "email": 0}

    folders = cfg["folders"]
    job = cfg["job"]
    scoring = cfg["scoring"]
    tg = cfg["telegram"]
    em = cfg["email"]

    for i, cv_file in enumerate(cv_files, 1):
        console.print(f"[dim]▶ Đang xử lý ({i}/{len(cv_files)}):[/] [white]{cv_file.name}[/white]")

        # 1. Parse
        cv = parse_cv(str(cv_file))
        stats["total"] += 1

        if cv.parse_error or not cv.raw_text.strip():
            console.print(f"  [red]✗ Parse lỗi: {cv.parse_error or 'Không có text'}[/red]")
            stats["errors"] += 1
            move_to_rejected(cv, folders["rejected"])
            # Tạo result giả để log
            from scorer import ScoringResult
            err_result = ScoringResult(0, 0, 0, False, scoring["accept_threshold"])
            append_log_csv(folders["logs"], cv, err_result, "ERROR", False, False)
            console.print()
            continue

        # 2. Score
        result = score_cv(
            raw_text=cv.raw_text,
            criteria=cfg["criteria"],
            threshold=scoring["accept_threshold"],
            max_possible=scoring["max_possible"]
        )

        # 3. Hiển thị kết quả
        print_cv_result(cv, result, i)

        tg_sent = False
        email_sent = False

        if result.passed:
            # ─ ACCEPT ─
            stats["accepted"] += 1
            dest = move_to_accepted(cv, folders["accepted"])

            # Gửi Telegram
            tg_sent = send_telegram(
                cv=cv, result=result,
                job_title=job["title"], company=job["company"],
                bot_token=tg["bot_token"], chat_id=tg["chat_id"]
            )
            if tg_sent:
                stats["telegram"] += 1

        else:
            # ─ REJECT ─
            stats["rejected"] += 1
            dest = move_to_rejected(cv, folders["rejected"])

            # Gửi rejection email
            email_sent = send_rejection_email(
                cv=cv, result=result,
                job_title=job["title"], company=job["company"],
                smtp_host=em["smtp_host"], smtp_port=em["smtp_port"],
                sender_email=em["sender_email"], sender_password=em["sender_password"],
                sender_name=em["sender_name"]
            )
            if email_sent:
                stats["email"] += 1

        # 4. Log
        status = "ACCEPTED" if result.passed else "REJECTED"
        append_log_csv(folders["logs"], cv, result, status, tg_sent, email_sent)
        append_log_json(folders["logs"], cv, result, status)
        console.print()

    elapsed = (datetime.now() - start_time).total_seconds()
    print_summary(stats, elapsed)
    console.print(f"\n[dim]📁 Accepted: [green]{folders['accepted']}[/green]  |  Rejected: [red]{folders['rejected']}[/red][/dim]")
    console.print(f"[dim]📊 Log CSV: {folders['logs']}/ats_log.csv[/dim]\n")


# ─────────────────────────────────────────────
#  CLI
# ─────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="ATS CV Scanner — Tự động đánh giá và phân loại CV",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ví dụ:
  python main.py
  python main.py --inbox path/to/cvs
  python main.py --config my_job.yaml --inbox my_cvs/

Cấu hình:
  Sao chép .env.example → .env và điền TELEGRAM_BOT_TOKEN, CHAT_ID,
  EMAIL_SENDER, EMAIL_PASSWORD trước khi chạy.
        """
    )
    parser.add_argument(
        "--inbox", default=None,
        help="Thư mục chứa CV cần scan (mặc định: giá trị trong config.yaml)"
    )
    parser.add_argument(
        "--config", default="config.yaml",
        help="Đường dẫn file cấu hình YAML (mặc định: config.yaml)"
    )
    args = parser.parse_args()

    if not os.path.exists(args.config):
        console.print(f"[red]❌ Không tìm thấy config file: {args.config}[/red]")
        sys.exit(1)

    cfg = load_config(args.config)

    inbox = args.inbox or cfg["folders"]["inbox"]
    if not os.path.exists(inbox):
        os.makedirs(inbox, exist_ok=True)
        console.print(f"[yellow]📁 Đã tạo thư mục inbox: {inbox}[/yellow]")

    scan_inbox(inbox, cfg)


if __name__ == "__main__":
    main()
