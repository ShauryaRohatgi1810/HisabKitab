import os, re, sqlite3, uuid
from datetime import datetime
from pathlib import Path
import pandas as pd
from flask import Flask, render_template, request, redirect, url_for, flash, send_file
from werkzeug.utils import secure_filename
from analyzer import analyze_transactions, extract_pdf, normalize_csv

BASE = Path(__file__).resolve().parent
UPLOAD_DIR = BASE / "uploads"
REPORT_DIR = BASE / "reports"
UPLOAD_DIR.mkdir(exist_ok=True)
REPORT_DIR.mkdir(exist_ok=True)
DB_PATH = BASE / "hisabkitab.db"
ALLOWED = {"csv", "pdf"}
app = Flask(__name__)
app.secret_key = os.environ.get("FINSIGHT_SECRET", "change-this-before-deployment")
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS analyses (
            id TEXT PRIMARY KEY, filename TEXT, created_at TEXT,
            income REAL, expenses REAL, net REAL, transaction_count INTEGER,
            flagged_count INTEGER, csv_path TEXT
        )""")

def parse_upload(path, ext):
    if ext == "csv":
        raw = pd.read_csv(path)
        return normalize_csv(raw)
    return extract_pdf(path)

@app.route("/")
def index():
    init_db()
    with db() as con:
        recent = con.execute("SELECT * FROM analyses ORDER BY created_at DESC LIMIT 5").fetchall()
    return render_template("index.html", recent=recent)

@app.route("/analyze", methods=["POST"])
def analyze():
    f = request.files.get("statement")
    if not f or not f.filename:
        flash("Choose a CSV or PDF statement first.", "error")
        return redirect(url_for("index"))
    filename = secure_filename(f.filename)
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED:
        flash("For this prototype, upload a CSV or PDF statement.", "error")
        return redirect(url_for("index"))
    saved = UPLOAD_DIR / f"{uuid.uuid4().hex}_{filename}"
    f.save(saved)
    try:
        df = parse_upload(saved, ext)
        result = analyze_transactions(df)
        analysis_id = uuid.uuid4().hex[:12]
        csv_path = REPORT_DIR / f"{analysis_id}_transactions.csv"
        result["transactions"].to_csv(csv_path, index=False)
        summary_path = REPORT_DIR / f"{analysis_id}_summary.txt"
        summary_path.write_text(
            f"HisabKitab summary\\nFile: {filename}\\n"
            f"Income: {result['income']:.2f}\\nExpenses: {result['expenses']:.2f}\\n"
            f"Net cash flow: {result['net']:.2f}\\n"
            f"Transactions: {len(result['transactions'])}\\n"
            f"Alerts: {len(result['alerts'])}\\n", encoding="utf-8")
        with db() as con:
            con.execute("INSERT INTO analyses VALUES (?,?,?,?,?,?,?,?,?)", (
                analysis_id, filename, datetime.now().strftime("%Y-%m-%d %H:%M"),
                result["income"], result["expenses"], result["net"],
                len(result["transactions"]), len(result["alerts"]), str(csv_path)
            ))
        return render_template("results.html", filename=filename, result=result,
                               analysis_id=analysis_id)
    except Exception as e:
        flash(f"Could not read this file: {e}", "error")
        return redirect(url_for("index"))

@app.route("/history")
def history():
    init_db()
    with db() as con:
        rows = con.execute("SELECT * FROM analyses ORDER BY created_at DESC").fetchall()
    return render_template("history.html", rows=rows)

@app.route("/download/<analysis_id>")
def download(analysis_id):
    with db() as con:
        row = con.execute("SELECT csv_path FROM analyses WHERE id=?", (analysis_id,)).fetchone()
    if not row or not Path(row["csv_path"]).exists():
        flash("Export file not found.", "error")
        return redirect(url_for("history"))
    return send_file(row["csv_path"], as_attachment=True,
                     download_name=f"hisabkitab_{analysis_id}_transactions.csv")

@app.route("/health")
def health():
    return {"status": "ok", "app": "HisabKitab"}

if __name__ == "__main__":
    init_db()
    app.run(host="127.0.0.1", port=5000, debug=False)
