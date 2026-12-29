import io, re, zipfile
from datetime import date, timedelta
from pathlib import Path
import fitz
import pandas as pd
from docx import Document
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel
from certificate_template import generate_certificate

app = FastAPI()
ALIASES = {
 "name":["name","student name","full name","candidate name","participant name"],
 "gender":["gender","sex"],
 "college":["college","college name","institution","institution name","institution or organization name","university"],
 "course":["course","course name","program","programme","internship field"],
 "start_date":["start date","internship start date","from date","from"],
 "end_date":["end date","to date","to"],
 "issue_date":["issue date","certificate date","date"],
 "reference":["reference","ref","reference number","certificate id"]
}
def normalize(s): return re.sub(r"[^a-z0-9]+"," ",str(s).lower()).strip()
def clean(v):
    if v is None:return ""
    if isinstance(v,(date,pd.Timestamp)):return v.strftime("%d %B %Y")
    if isinstance(v,str) and re.fullmatch(r"\\d{4}-\\d{2}-\\d{2}(?:[ T]\\d{2}:\\d{2}:\\d{2}(?:\\.\\d+)?)?",v.strip()):return pd.to_datetime(v).strftime("%d %B %Y")
    return str(v).strip()
def norm_name(v):
    return re.sub(r"\\s+"," ",str(v or "")).strip()
def map_row(row):
    source={normalize(k):v for k,v in row.items() if v is not None}
    mapped={k:next((clean(source[a]) for a in aliases if a in source and clean(source[a])), "") for k,aliases in ALIASES.items()}
    if not mapped["name"]:
        mapped["name"]=" ".join(filter(None,[clean(source.get("salutation")),clean(source.get("first name")),clean(source.get("last name"))]))
    if not mapped["course"]:
        # Prefer specific specialization over broad domain preference.
        candidates=[(k,clean(v)) for k,v in source.items() if k not in ("domain preference","domain preference 2") and clean(v) and any(term in k for term in ("embedded systems","software development","artificial intelligence","data science","specialization"))]
        mapped["course"]=next((v for _,v in candidates),clean(source.get("domain preference 2")) or clean(source.get("domain preference")))
    if mapped["start_date"] and not mapped["end_date"]:
        duration=clean(source.get("duration industrial training registration fees"))
        match=re.search(r"\b(I{1,3}|IV|V|VI|\d+)\s*(WEEKS?|DAYS?)\b",duration,re.I)
        if match:
            count={"I":1,"II":2,"III":3,"IV":4,"V":5,"VI":6}.get(match.group(1).upper())
            if count is None:count=int(match.group(1))
            days=count*(7 if match.group(2).upper().startswith("WEEK") else 1)
            start=pd.to_datetime(source.get("internship start date"),errors="coerce")
            if pd.notna(start):mapped["end_date"]=(start+timedelta(days=days-1)).strftime("%d %B %Y")
    return mapped
def read_file(raw, name):
    ext=Path(name).suffix.lower()
    if ext==".csv": return pd.read_csv(io.BytesIO(raw),dtype=str,keep_default_na=False).to_dict("records")
    if ext in (".xlsx",".xls"): return pd.read_excel(io.BytesIO(raw),dtype=str,keep_default_na=False).to_dict("records")
    if ext==".docx":
        d=Document(io.BytesIO(raw))
        for table in d.tables:
            rows=[[c.text.strip() for c in row.cells] for row in table.rows]
            if len(rows)>1:return [dict(zip(rows[0],row)) for row in rows[1:]]
        raise ValueError("Word file must contain a table with column headings.")
    if ext==".pdf":
        d=fitz.open(stream=raw,filetype="pdf")
        rows=[]
        for page in d:
            for table in page.find_tables().tables:
                data=table.extract()
                if len(data)>1:rows.extend(dict(zip(data[0],row)) for row in data[1:])
        if rows:return rows
        raise ValueError("No data table found in PDF. Export student details as CSV/Excel or use a text PDF with a table. OCR is not included in this version.")
    raise ValueError("Use CSV, XLSX, XLS, DOCX or PDF.")
@app.get("/",response_class=HTMLResponse)
def home(): return Path("index.html").read_text(encoding="utf-8")
@app.post("/api/upload")
async def upload(file:UploadFile=File(...)):
    raw=await file.read(15_000_001)
    if len(raw)>15_000_000:raise HTTPException(413,"Maximum file size is 15 MB.")
    try: rows=read_file(raw,file.filename or "")
    except Exception as e:raise HTTPException(400,str(e))
    if not rows:raise HTTPException(400,"No student records found.")
    if len(rows)>500:raise HTTPException(400,"Maximum 500 students per upload.")
    mapped=[map_row(row) for row in rows]
    if not any(row["name"] for row in mapped):raise HTTPException(400,"Student name column not detected. Use a column named Name or Student Name.")
    return {"rows":mapped}
class Batch(BaseModel):
    rows:list[dict[str,str]]
@app.post("/api/generate")
def generate(batch:Batch):
    if not 1<=len(batch.rows)<=500:raise HTTPException(400,"Provide 1–500 students.")
    buf=io.BytesIO()
    try:
        with zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED) as archive:
            for i,row in enumerate(batch.rows,1):
                if not row.get("name","").strip():raise ValueError(f"Student {i}: name is required.")
                row["reference"]=f"SK/INT/{i:02d}"
                if not row.get("end_date","").strip():raise ValueError(f"Student {i}: internship end date is required.")
                row["issue_date"]=row["end_date"]
                pdf=io.BytesIO()
                generate_certificate(pdf,row)
                pdf.seek(0)
                archive.writestr(f"{i:03d}_certificate.pdf",pdf.read())
    except Exception as e:raise HTTPException(400,str(e))
    return Response(buf.getvalue(),media_type="application/zip",headers={"Content-Disposition":"attachment; filename=certificates.zip"})
