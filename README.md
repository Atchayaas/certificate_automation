# CertForge — no-login version
Python 3.12 recommended on Windows.
1. py -3.12 -m venv .venv
2. .venv\\Scripts\\activate
3. python -m pip install -r requirements.txt
4. python -m uvicorn app:app --reload
5. Open http://localhost:8000
Upload student data, review and download ZIP.
Times New Roman must be installed in Windows Fonts.
No MySQL, XAMPP, authentication or .env required. Files are processed in memory; do not expose publicly without adding security controls. Supports CSV, Excel, Word tables and text PDF tables; scanned PDFs and arbitrary unstructured documents are not supported. A4 layout is screenshot-based, not measured from original PDF.
