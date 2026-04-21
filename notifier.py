"""
notifier.py
Gửi Telegram notification (accepted) và rejection email.
"""

import smtplib
import os
import requests
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional
from cv_parser import CVData
from scorer import ScoringResult


# ─────────────────────────────────────────────
#  TELEGRAM
# ─────────────────────────────────────────────

def _build_telegram_message(cv: CVData, result: ScoringResult, job_title: str, company: str) -> str:
    stars = "⭐" * min(int(result.total_score // 2), 5)
    bar_filled = int(result.percentage / 10)
    bar = "█" * bar_filled + "░" * (10 - bar_filled)

    matched_list = "\n".join(f"  ✅ {kw}" for kw in result.top_matched[:8])
    group_lines = []
    for g in result.groups:
        if g.matched or g.missed:
            pct = int(len(g.matched) / max(len(g.matched) + len(g.missed), 1) * 100)
            group_lines.append(f"  • {g.name}: {len(g.matched)}/{len(g.matched)+len(g.missed)} ({pct}%)")

    msg = f"""🎯 *ATS — CV PASSED* {stars}

👤 *{cv.candidate_name or 'Unknown'}*
📧 {cv.email or 'N/A'}  |  📱 {cv.phone or 'N/A'}
📄 `{cv.file_name}`

━━━━━━━━━━━━━━━━━━━━
💼 Vị trí: *{job_title}* — {company}
📊 Điểm: *{result.total_score:.1f}* / {result.max_score:.0f}
🔥 Match rate: [{bar}] {result.percentage:.0f}%
━━━━━━━━━━━━━━━━━━━━

🏷️ *Keywords khớp:*
{matched_list}

📋 *Theo nhóm tiêu chí:*
{chr(10).join(group_lines)}

✅ _CV này đã vượt ngưỡng {result.threshold:.0f} điểm — đã chuyển vào accepted/_"""
    return msg


def send_telegram(
    cv: CVData,
    result: ScoringResult,
    job_title: str,
    company: str,
    bot_token: str,
    chat_id: str
) -> bool:
    """Gửi Telegram message. Trả về True nếu thành công."""
    if not bot_token or not chat_id:
        print("  [Telegram] ⚠️  Chưa cấu hình BOT_TOKEN hoặc CHAT_ID — bỏ qua")
        return False

    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    text = _build_telegram_message(cv, result, job_title, company)

    try:
        resp = requests.post(url, json={
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "Markdown"
        }, timeout=10)
        if resp.status_code == 200:
            print("  [Telegram] ✅ Đã gửi notification")
            return True
        else:
            print(f"  [Telegram] ❌ Lỗi {resp.status_code}: {resp.text[:200]}")
            return False
    except Exception as e:
        print(f"  [Telegram] ❌ Exception: {e}")
        return False


# ─────────────────────────────────────────────
#  EMAIL (Rejection)
# ─────────────────────────────────────────────

def _build_rejection_html(
    candidate_name: str,
    job_title: str,
    company: str,
    score: float,
    threshold: float,
    matched_keywords: list
) -> str:
    kw_tags = "".join(
        f'<span style="background:#1e3a5f;color:#7dd3fc;padding:3px 10px;border-radius:12px;font-size:13px;margin:3px;display:inline-block;">{kw}</span>'
        for kw in matched_keywords[:6]
    )
    percentage = min(int(score / threshold * 100), 99)  # luôn < 100 khi reject

    return f"""<!DOCTYPE html>
<html lang="vi">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head>
<body style="margin:0;padding:0;background:#0f172a;font-family:'Segoe UI',Arial,sans-serif;">
  <div style="max-width:580px;margin:40px auto;background:#1e293b;border-radius:16px;overflow:hidden;border:1px solid #334155;">
    
    <!-- Header -->
    <div style="background:linear-gradient(135deg,#1d4ed8 0%,#0f172a 100%);padding:36px 40px;text-align:center;">
      <div style="font-size:40px;margin-bottom:8px;">💼</div>
      <h1 style="color:#f8fafc;margin:0;font-size:22px;font-weight:700;letter-spacing:0.5px;">{company}</h1>
      <p style="color:#94a3b8;margin:6px 0 0;font-size:14px;">Thông báo kết quả ứng tuyển</p>
    </div>

    <!-- Body -->
    <div style="padding:36px 40px;">
      <p style="color:#cbd5e1;font-size:16px;margin:0 0 8px;">Xin chào <strong style="color:#f1f5f9;">{candidate_name}</strong>,</p>
      <p style="color:#94a3b8;font-size:14px;line-height:1.7;margin:0 0 24px;">
        Cảm ơn bạn đã quan tâm và gửi hồ sơ ứng tuyển vào vị trí 
        <strong style="color:#60a5fa;">{job_title}</strong> tại {company}.
        Sau khi xem xét kỹ lưỡng, chúng tôi xin thông báo rằng hồ sơ của bạn chưa phù hợp 
        với yêu cầu tuyển dụng tại thời điểm này.
      </p>

      <!-- Score card -->
      <div style="background:#0f172a;border:1px solid #334155;border-radius:12px;padding:20px 24px;margin-bottom:24px;">
        <p style="color:#64748b;font-size:12px;text-transform:uppercase;letter-spacing:1px;margin:0 0 10px;">Kết quả đánh giá ATS</p>
        <div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap;">
          <div style="flex:1;background:#1e293b;border-radius:8px;height:8px;overflow:hidden;min-width:100px;">
            <div style="background:linear-gradient(90deg,#3b82f6,#06b6d4);width:{percentage}%;height:100%;border-radius:8px;"></div>
          </div>
          <span style="color:#f59e0b;font-size:20px;font-weight:700;">{score:.1f}</span>
          <span style="color:#475569;font-size:13px;">/ ngưỡng {threshold:.0f}</span>
        </div>
        {f'<div style="margin-top:14px;">{kw_tags}</div>' if kw_tags else ''}
      </div>

      <p style="color:#94a3b8;font-size:14px;line-height:1.7;margin:0 0 24px;">
        Chúng tôi trân trọng sự quan tâm của bạn và khuyến khích bạn tiếp tục phát triển 
        các kỹ năng chuyên môn. Hy vọng chúng ta có cơ hội hợp tác trong tương lai.
      </p>

      <div style="background:#0f172a;border-left:3px solid #3b82f6;padding:16px 20px;border-radius:0 8px 8px 0;">
        <p style="color:#64748b;font-size:12px;margin:0 0 4px;">Theo dõi cơ hội việc làm mới:</p>
        <p style="color:#60a5fa;font-size:14px;margin:0;">careers@{company.lower().replace(' ','')}. vn</p>
      </div>
    </div>

    <!-- Footer -->
    <div style="background:#0f172a;padding:20px 40px;text-align:center;border-top:1px solid #1e293b;">
      <p style="color:#334155;font-size:12px;margin:0;">
        Email này được gửi tự động bởi hệ thống ATS — {company}<br>
        Vui lòng không reply email này.
      </p>
    </div>
  </div>
</body>
</html>"""


def send_rejection_email(
    cv: CVData,
    result: ScoringResult,
    job_title: str,
    company: str,
    smtp_host: str,
    smtp_port: int,
    sender_email: str,
    sender_password: str,
    sender_name: str
) -> bool:
    """Gửi rejection email. Trả về True nếu thành công."""
    if not cv.email:
        print("  [Email] ⚠️  Không tìm thấy email của ứng viên — bỏ qua")
        return False

    if not sender_email or not sender_password:
        print("  [Email] ⚠️  Chưa cấu hình EMAIL_SENDER hoặc EMAIL_PASSWORD — bỏ qua")
        return False

    name = cv.candidate_name or "Ứng viên"
    html = _build_rejection_html(
        candidate_name=name,
        job_title=job_title,
        company=company,
        score=result.total_score,
        threshold=result.threshold,
        matched_keywords=result.top_matched
    )

    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"[{company}] Kết quả ứng tuyển vị trí {job_title}"
    msg["From"] = f"{sender_name} <{sender_email}>"
    msg["To"] = cv.email
    msg.attach(MIMEText(html, "html", "utf-8"))

    try:
        with smtplib.SMTP(smtp_host, smtp_port) as server:
            server.ehlo()
            server.starttls()
            server.login(sender_email, sender_password)
            server.sendmail(sender_email, cv.email, msg.as_string())
        print(f"  [Email] ✅ Đã gửi rejection đến {cv.email}")
        return True
    except Exception as e:
        print(f"  [Email] ❌ Lỗi gửi email: {e}")
        return False
