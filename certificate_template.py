"""A4 internship certificate renderer. Install reportlab and provide Times New Roman TTF files."""
import os
from pathlib import Path
from datetime import date, datetime
import re
from email.utils import parsedate_to_datetime
from xml.sax.saxutils import escape
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.enums import TA_JUSTIFY
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

def register_fonts(font_dir=None):
    if font_dir:
        regular, bold = Path(font_dir)/"times.ttf", Path(font_dir)/"timesbd.ttf"
    elif os.name == "nt":
        regular, bold = Path(os.environ.get("WINDIR", "C:/Windows"))/"Fonts/times.ttf", Path(os.environ.get("WINDIR", "C:/Windows"))/"Fonts/timesbd.ttf"
    else:
        regular, bold = Path("/usr/share/fonts/truetype/msttcorefonts/times.ttf"), Path("/usr/share/fonts/truetype/msttcorefonts/timesbd.ttf")
    if not regular.is_file() or not bold.is_file():
        raise FileNotFoundError("Times New Roman fonts not found. Pass font_dir containing times.ttf and timesbd.ttf.")
    if "CertTimes" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("CertTimes", str(regular)))
        pdfmetrics.registerFont(TTFont("CertTimesBold", str(bold)))
        pdfmetrics.registerFontFamily("CertTimes", normal="CertTimes", bold="CertTimesBold", italic="CertTimes", boldItalic="CertTimesBold")

def parse_date(value):
    if isinstance(value,(date,datetime)):return value
    text=str(value or "").strip()
    for pattern in ("%Y-%m-%d %H:%M:%S","%Y-%m-%d","%d %B %Y","%d %B %Y %H:%M:%S","%d.%m.%Y","%d/%m/%Y","%d-%m-%Y","%d %b %Y"):
        try:return datetime.strptime(text,pattern)
        except ValueError:pass
    raise ValueError(f"Invalid date: {text}. Use day/month/year or day Month year.")
def ordinal(day):
    return str(day)+("th" if 10<=day%100<=20 else {1:"st",2:"nd",3:"rd"}.get(day%10,"th"))
def date_range(start,end):
    a,b=parse_date(start),parse_date(end)
    if a>b:raise ValueError("Internship start date cannot be after end date.")
    if a.year!=b.year:return f"{ordinal(a.day)} {a:%B %Y} to {ordinal(b.day)} {b:%B %Y}"
    return f"{ordinal(a.day)} {a:%B} to {ordinal(b.day)} {b:%B %Y}"
def identity(data):
    name=re.sub(r"\s+"," ",str(data.get("name","")).strip())
    title=re.match(r"^(mr|mrs|ms|miss)\.?\s+",name,re.I)
    gender=str(data.get("gender","")).strip().lower()
    if gender in ("female","woman","girl"):gender="female"
    elif gender in ("male","man","boy"):gender="male"
    elif title:gender="male" if title.group(1).lower()=="mr" else "female"
    else:raise ValueError("Select Male/Female or add Mr./Ms. to the student name.")
    bare=name[title.end():] if title else name
    if not bare:raise ValueError("Student name is required.")
    return ("Mr. " if gender=="male" else "Ms. ")+bare,gender
def safe(value): return escape(str(value or ""))

def generate_certificate(output_path, data, font_dir=None):
    """data: reference, issue_date, name, college, course, start_date, end_date,
    company, signer. Dates may be ISO strings or already formatted strings."""
    register_fonts(font_dir)
    c = canvas.Canvas(output_path, pagesize=A4)
    width, height = A4
    c.setTitle("Internship Certificate")
    def baseline(y): return height-y
    c.setFont("CertTimesBold", 12)
    c.drawString(72, baseline(158), "Ref:")
    c.setFont("CertTimes", 12)
    c.drawString(100, baseline(158), str(data.get("reference", "")))
    issue = parse_date(data.get("end_date")).strftime("%d.%m.%Y")
    date_width = pdfmetrics.stringWidth("Date:", "CertTimesBold", 12) + 4 + pdfmetrics.stringWidth(issue, "CertTimes", 12)
    x = width-78-date_width
    c.setFont("CertTimesBold", 12)
    c.drawString(x, baseline(158), "Date:")
    c.setFont("CertTimes", 12)
    c.drawString(x+pdfmetrics.stringWidth("Date:", "CertTimesBold", 12)+4, baseline(158), issue)
    c.setFont("CertTimesBold", 14)
    c.drawCentredString(width/2, baseline(205), "INTERNSHIP CERTIFICATE")

    display_name, gender = identity(data)
    name=safe(display_name)
    college, course = [safe(data.get(k)) for k in ("college","course")]
    if not college or not course:raise ValueError("College and internship course are required.")
    dates=safe(date_range(data.get("start_date"),data.get("end_date")))
    subject, possessive, object_pronoun = ("he","his","him") if gender=="male" else ("she","her","her")
    paragraphs = [
      f"This is to certify that <b>{name}</b> from <b>{college}</b> has successfully Completed an <b>Internship Program</b> in the field of <b>{course}</b> from <b>{dates}.</b>",
      f"During {possessive} internship, {subject} demonstrated a keen interest in applying {possessive} theoretical knowledge to practical scenarios, making a notable contribution to the field. {subject.capitalize()} was punctual, diligent, and displayed a strong inquisitiveness towards learning.",
      f"We commend {possessive} efforts and wish {object_pronoun} success in {possessive} future endeavors."
    ]
    style = ParagraphStyle("body", fontName="CertTimes", fontSize=12, leading=21, alignment=TA_JUSTIFY, firstLineIndent=36)
    top = height-243
    for text in paragraphs:
        p = Paragraph(text, style)
        _, h = p.wrap(width-144, 500)
        if top-h < 230:
            raise ValueError("Certificate content exceeds available body space. Shorten the text or review the layout.")
        p.drawOn(c, 72, top-h)
        top -= h+12
    c.setFont("CertTimesBold", 12)
    c.drawString(72, baseline(484), "For " + str(data.get("company","SK TECH FORGE LLP")))
    c.drawString(102, baseline(550), str(data.get("signer","R.N.Ekambaram")))
    c.showPage()
    c.save()

if __name__ == "__main__":
    generate_certificate("certificate.pdf", {
        "reference":"SK/INT/309", "issue_date":"11.12.2026",
        "name":"Ms. Saranya S", "college":"Sri Ramakrishna Engineering College",
        "course":"Internet of Things", "start_date":"26th November",
        "end_date":"11th December 2026"
    })
