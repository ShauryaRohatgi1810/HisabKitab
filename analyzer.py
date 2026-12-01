
import re
import pandas as pd


# -------------------------------
# 1. MONEY AND DATA CLEANING
# -------------------------------

def money_value(value):
    if pd.isna(value):
        return 0.0

    text = str(value).strip()
    negative = text.startswith("(") and text.endswith(")")

    text = text.replace(",", "")
    text = text.replace("₹", "").replace("$", "").replace("INR", "")
    text = re.sub(r"[^0-9.\-]", "", text)

    try:
        amount = float(text) if text else 0.0
        return abs(amount) * (-1 if negative else 1)
    except ValueError:
        return 0.0


# -------------------------------
# 2. TRANSACTION CATEGORISATION
# -------------------------------

CATEGORY_RULES = {
    "Salary & Income": [
        "salary", "payroll", "stipend", "interest credit",
        "dividend", "refund"
    ],
    "Food & Dining": [
        "swiggy", "zomato", "restaurant", "cafe",
        "food", "dominos", "pizza", "mcdonald", "grocery", "groceries"
    ],
    "Shopping": [
        "amazon", "flipkart", "myntra", "shopping",
        "ajio", "meesho"
    ],
    "Transport": [
        "uber", "ola", "metro", "fuel", "petrol",
        "rapido", "irctc", "parking"
    ],
    "Bills & Utilities": [
        "electricity", "water bill", "broadband",
        "mobile recharge", "bill payment", "gas bill"
    ],
    "Rent & Housing": [
        "rent", "maintenance", "housing"
    ],
    "Healthcare": [
        "hospital", "pharmacy", "medical", "clinic",
        "apollo", "medicine"
    ],
    "Education": [
        "college", "school", "university", "tuition",
        "course fee", "udemy"
    ],
    "Entertainment": [
        "netflix", "spotify", "movie", "cinema",
        "hotstar", "prime video"
    ],
    "Transfer": [
        "upi", "transfer", "neft", "imps", "rtgs"
    ],
}


def categorize(description):
    text = str(description).lower()

    for category, keywords in CATEGORY_RULES.items():
        if any(keyword in text for keyword in keywords):
            return category

    return "Other"


# -------------------------------
# 3. CSV NORMALISATION
# -------------------------------

def normalize_csv(raw):
    if raw.empty:
        raise ValueError("The uploaded CSV contains no transactions.")

    columns = {
        str(column).strip().lower(): column
        for column in raw.columns
    }

    def find(*names):
        for name in names:
            for key, original in columns.items():
                if name in key:
                    return original
        return None

    date_col = find("transaction date", "date", "value date")
    desc_col = find(
        "description", "narration", "particulars",
        "details", "transaction remarks"
    )

    debit_col = find("debit", "withdrawal", "paid out")
    credit_col = find("credit", "deposit", "paid in")
    amount_col = find("amount", "transaction amount")

    if not desc_col:
        raise ValueError(
            "CSV needs a Description, Narration or Details column."
        )

    result = pd.DataFrame()

    result["date"] = (
        raw[date_col].astype(str).str.strip()
        if date_col else ""
    )

    result["description"] = (
        raw[desc_col].fillna("").astype(str).str.strip()
    )

    if debit_col or credit_col:
        result["debit"] = (
            raw[debit_col].apply(money_value)
            if debit_col else 0.0
        )
        result["credit"] = (
            raw[credit_col].apply(money_value)
            if credit_col else 0.0
        )

    elif amount_col:
        values = raw[amount_col].apply(money_value)

        result["debit"] = values.clip(upper=0).abs()
        result["credit"] = values.clip(lower=0)

    else:
        raise ValueError(
            "CSV needs Amount, Debit/Credit or Withdrawal/Deposit columns."
        )

    result["debit"] = result["debit"].clip(lower=0)
    result["credit"] = result["credit"].clip(lower=0)

    result = result[
        (result["description"] != "") &
        ((result["debit"] > 0) | (result["credit"] > 0))
    ]

    if result.empty:
        raise ValueError("No valid financial transactions were found.")

    return result.reset_index(drop=True)


# -------------------------------
# 4. PDF TEXT EXTRACTION
# -------------------------------



def extract_pdf(path):
    import pdfplumber

    # First try structured table extraction. This preserves separate
    # Debit and Credit columns in statements that use tabular layouts.
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            for table in page.extract_tables() or []:
                if not table:
                    continue

                for header_index, header in enumerate(table):
                    headers = [
                        str(cell or "").strip().lower()
                        for cell in header
                    ]

                    date_col = next(
                        (i for i, h in enumerate(headers) if "date" in h),
                        None
                    )
                    desc_col = next(
                        (i for i, h in enumerate(headers)
                         if "description" in h or "particular" in h or "narration" in h),
                        None
                    )
                    debit_col = next(
                        (i for i, h in enumerate(headers) if "debit" in h),
                        None
                    )
                    credit_col = next(
                        (i for i, h in enumerate(headers) if "credit" in h),
                        None
                    )

                    if None in (date_col, desc_col, debit_col, credit_col):
                        continue

                    def table_amount(value):
                        value = str(value or "").strip()
                        if not value or value in ("-", "—", "–"):
                            return 0.0
                        value = (
                            value.replace("₹", "")
                            .replace("Rs.", "")
                            .replace("Rs", "")
                            .replace(",", "")
                            .strip()
                        )
                        value = value.replace("(", "-").replace(")", "")
                        value = re.sub(r"(?i)\s*(DR|CR)$", "", value).strip()
                        try:
                            return abs(float(value))
                        except ValueError:
                            return 0.0

                    table_rows = []

                    for row in table[header_index + 1:]:
                        if not row:
                            continue

                        row = list(row)
                        if len(row) <= max(date_col, desc_col, debit_col, credit_col):
                            continue

                        date_value = str(row[date_col] or "").strip()
                        description = str(row[desc_col] or "").strip()

                        if not date_value or not description:
                            continue

                        if "date" in date_value.lower():
                            continue

                        debit = table_amount(row[debit_col])
                        credit = table_amount(row[credit_col])

                        if debit == 0 and credit == 0:
                            continue

                        table_rows.append({
                            "date": date_value,
                            "description": description,
                            "debit": debit,
                            "credit": credit
                        })

                    if table_rows:
                        result = pd.DataFrame(table_rows)
                        result.attrs["used_ocr"] = False
                        return result

    # 1. Extract selectable text and tables first.
    tables = []
    with pdfplumber.open(path) as pdf:
        text = "\\n".join(page.extract_text() or "" for page in pdf.pages)
        for page in pdf.pages:
            tables.extend(page.extract_tables() or [])

    # Prefer explicit Debit and Credit columns when available.
    for table in tables:
        for hi, header in enumerate(table):
            cells = [str(x or "").lower().strip() for x in header]
            indexes = [
                next((i for i, x in enumerate(cells) if "date" in x), None),
                next((i for i, x in enumerate(cells) if any(k in x for k in ("description", "narration", "particular", "details"))), None),
                next((i for i, x in enumerate(cells) if "debit" in x or "withdrawal" in x), None),
                next((i for i, x in enumerate(cells) if "credit" in x or "deposit" in x), None)
            ]
            if any(i is None for i in indexes):
                continue

            date_i, desc_i, debit_i, credit_i = indexes
            parsed = []
            for row in table[hi + 1:]:
                if not row or max(indexes) >= len(row):
                    continue
                date_match = re.search(
                    r"\\d{1,2}[/-]\\d{1,2}[/-]\\d{2,4}|\\d{4}[/-]\\d{1,2}[/-]\\d{1,2}",
                    str(row[date_i] or "")
                )
                description = str(row[desc_i] or "").strip()

                def amount(value):
                    value = str(value or "").replace(",", "").replace("₹", "").replace("Rs.", "").strip()
                    match = re.search(r"\\d+(?:\\.\\d{1,2})?", value)
                    return float(match.group()) if match else 0.0

                if not date_match or not description:
                    continue
                debit = amount(row[debit_i])
                credit = amount(row[credit_i])
                if debit or credit:
                    parsed.append({
                        "date": date_match.group(),
                        "description": description,
                        "debit": debit,
                        "credit": credit
                    })

            if parsed:
                result = pd.DataFrame(parsed)
                result.attrs["used_ocr"] = False
                return result

    used_ocr = False
    # 2. Fallback to OCR for scanned PDFs.
    if len(text.strip()) < 40:
        used_ocr = True
        try:
            import pytesseract
            from pdf2image import convert_from_path

            images = convert_from_path(path, dpi=250)

            ocr_text = "\n".join(
                pytesseract.image_to_string(image, config="--psm 6")
                for image in images
            )

            if len(ocr_text.strip()) > len(text.strip()):
                text = ocr_text

        except ImportError:
            raise ValueError(
                "OCR libraries are missing. Run: "
                "pip install pytesseract pdf2image Pillow"
            )
        except Exception as error:
            raise ValueError(f"Could not perform OCR: {error}")

    if not text.strip():
        raise ValueError("No readable text found in this PDF.")

    # 3. Recognise multiple common date formats.
    date_pattern = (
        r"\d{4}[/-]\d{1,2}[/-]\d{1,2}"
        r"|\d{1,2}[/-]\d{1,2}[/-]\d{2,4}"
        r"|\d{1,2}-[A-Za-z]{3}-\d{2,4}"
    )

    # Amounts can include commas, decimals, signs,
    # parentheses, currency symbols and DR/CR markers.
    amount_pattern = re.compile(
        r"(?<!\w)[+-]?\s*(?:₹|Rs\.?\s*)?"
        r"\(?\d[\d,]*(?:\.\d{1,2})?\)?"
        r"\s*(?:DR|CR)?(?!\w)",
        re.IGNORECASE
    )

    rows = []

    for line in text.splitlines():
        line = line.strip()

        date_match = re.match(
            r"^(" + date_pattern + r")\s+(.+)$",
            line
        )

        if not date_match:
            continue

        date = date_match.group(1)
        remainder = date_match.group(2).strip()

        # Extract amount-like tokens after the date.
        matches = list(amount_pattern.finditer(remainder))

        if not matches:
            continue

        # We need a transaction description too.
        description = remainder[:matches[0].start()].strip()

        if not description:
            continue

        # Remove stray separators from descriptions.
        description = description.strip(" |:-")

        tokens = [
            match.group().strip()
            for match in matches
        ]

        # Convert an amount token into a numeric value.
        def parse_token(token):
            token = token.upper().replace("DR", "").replace("CR", "")
            token = token.replace("₹", "").replace("RS.", "").replace("RS", "")
            token = token.replace(",", "").strip()

            negative = (
                token.startswith("-")
                or (token.startswith("(") and token.endswith(")"))
            )

            token = token.replace("(", "").replace(")", "")
            token = token.replace("+", "").replace("-", "").strip()

            try:
                value = float(token)
                return -value if negative else value
            except ValueError:
                return None

        # Explicit DR/CR markers or signed values take priority.
        marked = [
            token for token in tokens
            if re.search(r"\b(?:DR|CR)\b", token, re.IGNORECASE)
            or token.strip().startswith(("+", "-"))
            or ("(" in token and ")" in token)
        ]

        debit = 0.0
        credit = 0.0

        if marked:
            token = marked[-1]
            value = parse_token(token)

            if value is None:
                continue

            if re.search(r"\bCR\b", token, re.IGNORECASE):
                credit = abs(value)
            else:
                debit = abs(value) if value != 0 else 0.0
                if value < 0:
                    debit = abs(value)

        elif len(tokens) >= 2:
            # Common debit / credit / balance layouts.
            # First two values are treated as debit and credit.
            debit_value = parse_token(tokens[0])
            credit_value = parse_token(tokens[1])

            if debit_value is None or credit_value is None:
                continue

            debit = abs(debit_value)
            credit = abs(credit_value)

        else:
            value = parse_token(tokens[0])

            if value is None:
                continue

            debit = abs(value)

        # Ignore rows where both sides are zero.
        if debit == 0 and credit == 0:
            continue

        rows.append({
            "date": date,
            "description": description,
            "debit": debit,
            "credit": credit
        })

    if not rows:
        raise ValueError(
            "Text was extracted, but no transactions were recognised. "
            "The statement may use an unsupported layout."
        )


    result = pd.DataFrame(rows)
    result.attrs["used_ocr"] = used_ocr
    return result



# -------------------------------
# 5. ANOMALY DETECTION
# -------------------------------

def find_unusual_transactions(df):
    debits = df.loc[df["debit"] > 0, "debit"]

    if len(debits) < 5:
        return pd.Series(False, index=df.index), None

    q1 = debits.quantile(0.25)
    q3 = debits.quantile(0.75)
    iqr = q3 - q1

    # Upper outlier threshold using the IQR method.
    threshold = q3 + (1.5 * iqr)

    # Avoid flagging every transaction when values are similar.
    threshold = max(threshold, debits.median() * 2)

    flags = df["debit"] > threshold

    return flags, float(threshold)


# -------------------------------
# 6. COMPLETE TRANSACTION ANALYSIS
# -------------------------------

def analyze_transactions(df):
    df = df.copy()
    used_ocr = df.attrs.get("used_ocr", False)

    required = ["description", "debit", "credit"]

    for column in required:
        if column not in df.columns:
            raise ValueError(
                f"Missing required transaction column: {column}"
            )

    if "date" not in df.columns:
        df["date"] = ""

    df["date"] = df["date"].fillna("").astype(str)
    df["description"] = (
        df["description"].fillna("").astype(str).str.strip()
    )

    for column in ["debit", "credit"]:
        df[column] = (
            pd.to_numeric(df[column], errors="coerce")
            .fillna(0)
            .abs()
        )

    df = df[
        (df["description"] != "") &
        ((df["debit"] > 0) | (df["credit"] > 0))
    ].copy()

    if df.empty:
        raise ValueError("No valid transactions available for analysis.")

    df["category"] = df["description"].apply(categorize)

    df["net_amount"] = df["credit"] - df["debit"]

    # Possible duplicate transactions.
    df["possible_duplicate"] = df.duplicated(
        subset=["date", "description", "debit", "credit"],
        keep=False
    )

    # Statistically unusual debits.
    unusual_flags, threshold = find_unusual_transactions(df)
    df["unusual_amount"] = unusual_flags

    # Explainable review alerts.
    alerts = []

    for _, row in df.iterrows():
        reasons = []

        if row["possible_duplicate"]:
            reasons.append(
                "Possible duplicate: same date, description and amount."
            )

        if row["unusual_amount"]:
            reasons.append(
                f"Unusually large debit compared with this file "
                f"(above ₹{threshold:,.2f})."
            )

        if reasons:
            alerts.append({
                "date": row["date"],
                "description": row["description"],
                "amount": float(row["debit"] or row["credit"]),
                "reasons": reasons
            })

    # Category-wise expense totals.
    category_data = (
        df.groupby("category")["debit"]
        .sum()
        .sort_values(ascending=False)
    )

    income = float(df["credit"].sum())
    expenses = float(df["debit"].sum())

    # Financial insights for the dashboard.
    insights = []

    if income > 0:
        savings_rate = ((income - expenses) / income) * 100
        insights.append(
            f"Your savings rate is {savings_rate:.1f}%."
        )
    else:
        insights.append(
            "No income was identified to calculate a savings rate."
        )

    if not category_data.empty:
        top_category = category_data.index[0]
        top_amount = category_data.iloc[0]
        insights.append(
            f"Your highest spending category is {top_category} "
            f"at ₹{top_amount:,.2f}."
        )

    debit_rows = df[df["debit"] > 0]
    if not debit_rows.empty:
        largest = debit_rows.loc[debit_rows["debit"].idxmax()]
        insights.append(
            f"Your largest recorded expense is "
            f"{largest['description']} at ₹{largest['debit']:,.2f}."
        )

    if expenses > income:
        insights.append(
            "Your expenses exceed your recorded income in this statement."
        )
    else:
        insights.append(
            "Your recorded income is higher than your expenses."
        )

    # Monthly comparison is calculated from transaction dates.
    # Parse ISO dates as year-first and other common dates as day-first.
    parsed_dates = []
    for raw_date in df["date"]:
        value = str(raw_date).strip()
        if not value:
            parsed_dates.append(pd.NaT)
            continue
        try:
            if re.match(r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}$", value):
                parsed_dates.append(pd.to_datetime(value, errors="coerce", yearfirst=True, dayfirst=False))
            else:
                parsed_dates.append(pd.to_datetime(value, errors="coerce", dayfirst=True))
        except (TypeError, ValueError):
            parsed_dates.append(pd.NaT)

    date_series = pd.Series(parsed_dates, index=df.index)
    monthly_data = []
    valid_date_mask = date_series.notna()

    if valid_date_mask.any():
        monthly_frame = df.loc[valid_date_mask, ["debit", "credit"]].copy()
        monthly_frame["month_period"] = date_series.loc[valid_date_mask].dt.to_period("M")
        monthly_totals = (
            monthly_frame.groupby("month_period")
            .agg(income=("credit", "sum"), expenses=("debit", "sum"))
            .sort_index()
        )

        previous_expenses = None
        for month_period, values in monthly_totals.iterrows():
            month_expenses = float(values["expenses"])
            change_pct = None
            if previous_expenses is not None and previous_expenses != 0:
                change_pct = ((month_expenses - previous_expenses) / previous_expenses) * 100

            month_income = float(values["income"])
            monthly_data.append({
                "month": month_period.strftime("%b %Y"),
                "income": month_income,
                "expenses": month_expenses,
                "net": month_income - month_expenses,
                "expense_change_pct": change_pct
            })
            previous_expenses = month_expenses

    monthly_comparison_insight = None
    if len(monthly_data) >= 2:
        latest = monthly_data[-1]
        previous = monthly_data[-2]
        if previous["expenses"] > 0:
            change = latest["expense_change_pct"]
            direction = "increased" if change > 0 else "decreased" if change < 0 else "did not change"
            monthly_comparison_insight = (
                f"Spending {direction} by {abs(change):.1f}% in {latest['month']} "
                f"compared with {previous['month']}."
            )
        else:
            monthly_comparison_insight = (
                f"Monthly spending comparison is available through {latest['month']}; "
                "the previous month had no recorded expenses."
            )
    elif len(monthly_data) == 1:
        monthly_comparison_insight = (
            "Only one month of dated transactions was found. Upload a statement "
            "covering multiple months to compare monthly spending."
        )
    else:
        monthly_comparison_insight = (
            "Monthly comparison is unavailable because usable transaction dates "
            "were not found in this statement."
        )

    return {
        "transactions": df,
        "insights": insights,
        "monthly_data": monthly_data,
        "monthly_comparison_insight": monthly_comparison_insight,
        "used_ocr": used_ocr,
        "income": income,
        "expenses": expenses,
        "net": income - expenses,
        "alerts": alerts,
        "categories": [
            {"name": str(name), "value": float(value)}
            for name, value in category_data.items()
            if value > 0
        ],
        "transaction_count": len(df),
        "duplicate_count": int(df["possible_duplicate"].sum()),
        "unusual_count": int(df["unusual_amount"].sum()),
        "anomaly_threshold": threshold
    }

