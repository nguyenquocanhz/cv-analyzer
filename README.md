# 🎯 ATS CV Scanner

Hệ thống tự động đánh giá CV theo keyword, phân loại accepted/rejected,
gửi Telegram notification và rejection email — viết bằng Python.

---

## 📁 Cấu trúc project

```
ats_scanner/
├── main.py              # Entry point
├── cv_parser.py         # Parse PDF / DOCX → text
├── scorer.py            # Keyword matching & scoring
├── notifier.py          # Telegram + Email
├── file_manager.py      # Copy CV vào thư mục, ghi log
├── config.yaml          # Tiêu chí tuyển dụng, ngưỡng điểm
├── .env.example         # Template biến môi trường
├── requirements.txt
└── cvs/
    ├── inbox/           # Bỏ CV vào đây để scan
    ├── accepted/        # CV pass ngưỡng điểm
    └── rejected/        # CV bị từ chối
└── logs/
    ├── ats_log.csv      # Log tất cả kết quả
    └── detail/          # JSON chi tiết từng CV
```

---

## ⚙️ Cài đặt

```bash
pip install -r requirements.txt
cp .env.example .env
# Điền thông tin thật vào .env
```

---

## 🔧 Cấu hình `.env`

```env
TELEGRAM_BOT_TOKEN=123456:ABC...
TELEGRAM_CHAT_ID=-1001234567890   # Group/channel ID
EMAIL_SENDER=hr@company.vn
EMAIL_PASSWORD=app_password       # Gmail App Password
```

> **Gmail App Password**: Google Account → Security → 2-Step Verification → App Passwords

> **Telegram Chat ID**: Thêm bot vào group → gọi `getUpdates` API để lấy `chat.id`

---

## 📝 Cấu hình `config.yaml`

### Thêm keyword mới:
```yaml
criteria:
  technical_required:
    weight: 2.0          # Trọng số — keyword quan trọng thì weight cao
    keywords:
      - python
      - django
      - your_keyword_here
```

### Điều chỉnh ngưỡng điểm:
```yaml
scoring:
  accept_threshold: 6.0  # >= 6.0 → PASS, < 6.0 → REJECT
  max_possible: 20.0     # Dùng để tính % hiển thị
```

---

## 🚀 Chạy

```bash
# Bỏ CV vào cvs/inbox/ rồi:
python main.py

# Chỉ định thư mục khác:
python main.py --inbox /path/to/cv/folder

# Dùng config khác (ví dụ: tuyển Designer):
python main.py --config designer_job.yaml
```

---

## 🔄 Luồng xử lý

```
CV (PDF/DOCX)
     │
     ▼
  cv_parser.py → extract text, email, phone, name
     │
     ▼
  scorer.py → keyword matching, tính điểm
     │
  ┌──┴──────────────────────┐
  │ score >= threshold?      │
  │                          │
 YES                         NO
  │                          │
  ▼                          ▼
accepted/            rejected/
  +                    +
Telegram             Email
notify               rejection
  +                    +
CSV/JSON log         CSV/JSON log
```

---

## 📊 Log CSV

File `logs/ats_log.csv` chứa:

| Cột | Mô tả |
|-----|-------|
| timestamp | Thời gian scan |
| file_name | Tên file CV |
| candidate_name | Tên ứng viên |
| email | Email detect được |
| score | Điểm tổng |
| percentage | % match rate |
| status | ACCEPTED / REJECTED / ERROR |
| top_keywords | Top 5 keyword khớp |
| telegram_sent | Đã gửi Telegram? |
| email_sent | Đã gửi email? |

---

## 💡 Tips

- **Nhiều vị trí**: Tạo nhiều file `frontend_dev.yaml`, `backend_dev.yaml`...
- **Batch scan tự động**: Kết hợp với cron job hoặc watchdog để watch folder
- **Email ứng viên không có**: Log ghi `email_sent=False`, cần điền tay
- **PDF scan ảnh**: `pdfplumber` không đọc được → cần OCR (Tesseract)
