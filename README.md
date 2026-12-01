# HisabKitab — AI Finance Analytics

A local Flask prototype that extracts transactions from CSV and supported PDF bank-statement layouts, calculates financial summaries, and presents spending insights.

## Features

- Upload CSV and PDF statements.
- Extract dates, descriptions, debit and credit values from supported layouts.
- OCR fallback for scanned PDFs when Tesseract and Poppler are installed.
- Calculate total income, expenses, net cash flow and savings rate.
- Categorise spending using transparent keyword rules.
- Flag possible duplicate transactions and unusually large debits for human review.
- View spending by category with percentage labels and rupee amounts in the chart legend/tooltips.
- Compare monthly income, expenses and net cash flow when the uploaded statement contains dates across at least two months.
- See month-on-month expense change percentages.
- Ask basic questions about the currently uploaded statement using a rule-based assistant.
- View analysis history and download extracted transaction CSV files.

## Multi-month demo dataset

`static/FinSightAI_MultiMonth_Test_Dataset.csv` contains 72 synthetic transactions from January through June 2026. It is intended to demonstrate monthly comparison. Expected monthly debit totals:

| Month | Expenses |
|---|---:|
| Jan 2026 | ₹22,998 |
| Feb 2026 | ₹26,909 |
| Mar 2026 | ₹25,409 |
| Apr 2026 | ₹27,189 |
| May 2026 | ₹34,219 |
| Jun 2026 | ₹25,399 |

May spending is 25.9% higher than April; June spending is 25.8% lower than May.

Upload this CSV from the website to see the monthly comparison chart and table.

## Run on macOS

1. Open Terminal and move into this folder:
   `cd ~/Downloads/"FinSightAI_Website 2"`
2. Create a virtual environment:
   `python3 -m venv .venv`
3. Activate it:
   `source .venv/bin/activate`
4. Install Python packages:
   `pip install -r requirements.txt`
5. Run the application:
   `python app.py`
6. Open `http://127.0.0.1:5000`.

For scanned PDF OCR, install Tesseract and Poppler using Homebrew:
`brew install tesseract poppler`

## Important limitations

- PDF parsing is layout-dependent; it does not support every bank's PDF format.
- OCR may misread dates, descriptions, amounts or debit/credit direction. Verify OCR results manually.
- Categorisation is keyword/rule-based, not a trained machine-learning classifier.
- The financial assistant is rule-based and answers from the currently uploaded statement; it is not an LLM chatbot.
- Duplicate detection and unusual-expense flags are heuristics, not proof of fraud or error.
- Monthly comparisons require usable transaction dates from at least two different months.
- The prototype runs locally and is not production-hardened.

## Safety and privacy

Use synthetic or anonymised financial data. Do not expose the development server to the public internet. Before public deployment, add authentication, HTTPS, secure storage, upload scanning, rate limits, retention controls and a privacy policy. Set a strong `FINSIGHT_SECRET` environment variable before deployment.
