# HisabKitab — AI Finance Analytics

HisabKitab is a web-based finance analytics application that helps users understand and analyse their bank statements.

Users can upload bank statements in PDF or CSV format and view a summary of their financial activity, including income, expenses, balance and spending patterns.

## Features

- Upload bank statements in PDF and CSV formats.
- Extract transaction details from bank statements.
- Calculate total income, expenses and net balance.
- Categorise transactions based on their descriptions.
- View spending breakdowns through charts.
- Compare monthly income and expenses.
- Identify unusual transactions.
- Ask basic questions about the uploaded statement.
- View previous analyses.
- Download transaction data in CSV format.

## Technologies Used

- Python
- Flask
- Pandas
- HTML, CSS and JavaScript
- Chart.js
- SQLite
- Tesseract OCR
- pdfplumber
- pdf2image

## How to Run

**1. Clone the repository**

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
```

**2. Open the project folder**

```bash
cd HisabKitab
```

**3. Install the required packages**

```bash
pip install -r requirements.txt
```

**4. Install additional OCR dependencies**

Tesseract OCR and Poppler are required for processing scanned PDF statements.

**5. Run the application**

```bash
python app.py
```

After starting the application, open it in a browser on the same computer.

## AI and Data Analytics

HisabKitab combines document text extraction, OCR and data analytics to process bank statements.

- **Computer Vision:** OCR is used to extract text from scanned bank statements.
- **Natural Language Processing:** Text processing helps interpret transaction descriptions and basic user questions.
- **Data Analytics:** Financial summaries, spending patterns, monthly comparisons and unusual transaction alerts are generated using data analysis techniques.

Transaction categorisation and question answering currently use rule-based logic. The project does not claim to use a trained machine learning model or an external generative AI API.

## Limitations

- Different banks use different statement formats, so extraction accuracy may vary.
- Scanned PDF statements may require manual verification.
- Transaction categorisation and question answering are rule-based.
- Unusual transaction alerts are statistical indicators and should not be treated as confirmed fraud detection.

## Note

Use sample or dummy bank statements while testing the application. Avoid uploading or sharing sensitive financial information publicly.