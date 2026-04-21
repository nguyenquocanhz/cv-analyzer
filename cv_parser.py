"""
cv_parser.py
Trích xuất text từ PDF hoặc DOCX, kèm metadata cơ bản.
"""

import re
import os
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class CVData:
    file_path: str
    file_name: str
    raw_text: str
    email: Optional[str] = None
    phone: Optional[str] = None
    candidate_name: Optional[str] = None
    word_count: int = 0
    parse_error: Optional[str] = None

    def __post_init__(self):
        self.word_count = len(self.raw_text.split())
        if not self.email:
            self.email = self._extract_email()
        if not self.phone:
            self.phone = self._extract_phone()
        if not self.candidate_name:
            self.candidate_name = self._guess_name()

    def _extract_email(self) -> Optional[str]:
        pattern = r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}"
        match = re.search(pattern, self.raw_text)
        return match.group(0) if match else None

    def _extract_phone(self) -> Optional[str]:
        # Hỗ trợ định dạng VN và quốc tế
        pattern = r"(\+84|0)(3[2-9]|5[6-9]|7[06-9]|8[0-9]|9[0-9])[0-9]{7}"
        match = re.search(pattern, self.raw_text.replace(" ", "").replace("-", ""))
        if match:
            return match.group(0)
        # fallback: số điện thoại chung
        pattern2 = r"(\+?\d[\d\s\-]{8,14}\d)"
        match2 = re.search(pattern2, self.raw_text)
        return match2.group(0).strip() if match2 else None

    def _guess_name(self) -> str:
        """Đoán tên từ tên file hoặc dòng đầu của CV."""
        # Thử lấy từ tên file: "NguyenVanA_CV.pdf" → "NguyenVanA"
        stem = Path(self.file_name).stem
        cleaned = re.sub(r"[_\-\.](cv|resume|vitae).*", "", stem, flags=re.IGNORECASE).strip()
        if cleaned and len(cleaned) > 1:
            return cleaned.replace("_", " ").replace("-", " ").title()

        # Thử lấy từ dòng đầu tiên của text
        first_lines = self.raw_text.strip().split("\n")[:3]
        for line in first_lines:
            line = line.strip()
            if 2 <= len(line.split()) <= 5 and not re.search(r"@|http|www", line):
                return line.title()
        return "Candidate"


def parse_pdf(file_path: str) -> CVData:
    try:
        import pdfplumber
        text_parts = []
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                t = page.extract_text()
                if t:
                    text_parts.append(t)
        full_text = "\n".join(text_parts)
        if not full_text.strip():
            return CVData(
                file_path=file_path,
                file_name=os.path.basename(file_path),
                raw_text="",
                parse_error="PDF không có text layer (có thể là ảnh scan)"
            )
        return CVData(
            file_path=file_path,
            file_name=os.path.basename(file_path),
            raw_text=full_text
        )
    except Exception as e:
        return CVData(
            file_path=file_path,
            file_name=os.path.basename(file_path),
            raw_text="",
            parse_error=str(e)
        )


def parse_docx(file_path: str) -> CVData:
    try:
        from docx import Document
        doc = Document(file_path)
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        # Lấy cả text trong bảng
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    if cell.text.strip():
                        paragraphs.append(cell.text)
        full_text = "\n".join(paragraphs)
        return CVData(
            file_path=file_path,
            file_name=os.path.basename(file_path),
            raw_text=full_text
        )
    except Exception as e:
        return CVData(
            file_path=file_path,
            file_name=os.path.basename(file_path),
            raw_text="",
            parse_error=str(e)
        )


def parse_cv(file_path: str) -> CVData:
    """Auto-detect định dạng và parse CV."""
    ext = Path(file_path).suffix.lower()
    if ext == ".pdf":
        return parse_pdf(file_path)
    elif ext in (".docx", ".doc"):
        return parse_docx(file_path)
    else:
        return CVData(
            file_path=file_path,
            file_name=os.path.basename(file_path),
            raw_text="",
            parse_error=f"Định dạng không hỗ trợ: {ext}"
        )
