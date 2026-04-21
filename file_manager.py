"""
file_manager.py
Quản lý việc copy/move CV vào thư mục accepted hoặc rejected,
và ghi log kết quả.
"""

import os
import shutil
import json
import csv
from datetime import datetime
from pathlib import Path
from cv_parser import CVData
from scorer import ScoringResult


def _safe_copy(src: str, dest_dir: str) -> str:
    """Copy file vào dest_dir, tự đổi tên nếu trùng."""
    os.makedirs(dest_dir, exist_ok=True)
    filename = os.path.basename(src)
    dest_path = os.path.join(dest_dir, filename)

    # Nếu trùng tên → thêm timestamp
    if os.path.exists(dest_path):
        stem = Path(filename).stem
        ext = Path(filename).suffix
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        dest_path = os.path.join(dest_dir, f"{stem}_{ts}{ext}")

    shutil.copy2(src, dest_path)
    return dest_path


def move_to_accepted(cv: CVData, accepted_dir: str) -> str:
    dest = _safe_copy(cv.file_path, accepted_dir)
    print(f"  [File] ✅ Moved → accepted/ : {os.path.basename(dest)}")
    return dest


def move_to_rejected(cv: CVData, rejected_dir: str) -> str:
    dest = _safe_copy(cv.file_path, rejected_dir)
    print(f"  [File] 🗑️  Moved → rejected/: {os.path.basename(dest)}")
    return dest


def append_log_csv(
    log_dir: str,
    cv: CVData,
    result: ScoringResult,
    status: str,
    telegram_sent: bool,
    email_sent: bool
):
    """Ghi 1 dòng log vào ats_log.csv."""
    os.makedirs(log_dir, exist_ok=True)
    log_file = os.path.join(log_dir, "ats_log.csv")
    is_new = not os.path.exists(log_file)

    row = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "file_name": cv.file_name,
        "candidate_name": cv.candidate_name or "",
        "email": cv.email or "",
        "phone": cv.phone or "",
        "score": result.total_score,
        "max_score": result.max_score,
        "percentage": result.percentage,
        "passed": result.passed,
        "status": status,
        "top_keywords": ", ".join(result.top_matched[:5]),
        "telegram_sent": telegram_sent,
        "email_sent": email_sent,
        "word_count": cv.word_count,
        "parse_error": cv.parse_error or "",
    }

    with open(log_file, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=row.keys())
        if is_new:
            writer.writeheader()
        writer.writerow(row)


def append_log_json(
    log_dir: str,
    cv: CVData,
    result: ScoringResult,
    status: str
):
    """Ghi JSON chi tiết vào logs/detail/."""
    detail_dir = os.path.join(log_dir, "detail")
    os.makedirs(detail_dir, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    stem = Path(cv.file_name).stem
    json_file = os.path.join(detail_dir, f"{stem}_{ts}.json")

    data = {
        "timestamp": datetime.now().isoformat(),
        "file": cv.file_name,
        "candidate": {
            "name": cv.candidate_name,
            "email": cv.email,
            "phone": cv.phone,
            "word_count": cv.word_count
        },
        "result": {
            "score": result.total_score,
            "max_score": result.max_score,
            "percentage": result.percentage,
            "passed": result.passed,
            "threshold": result.threshold,
            "status": status,
            "groups": [
                {
                    "name": g.name,
                    "weight": g.weight,
                    "matched": g.matched,
                    "missed": g.missed,
                    "raw_score": g.raw_score
                }
                for g in result.groups
            ]
        }
    }

    with open(json_file, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
