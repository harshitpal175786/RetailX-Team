from pathlib import Path
import pandas as pd
import json
import re
from xml.sax.saxutils import escape
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table,
    TableStyle, PageBreak
)

# ==================================================
# CONFIGURATION
# ==================================================
BASE = Path(__file__).resolve().parents[2]
SOURCE = BASE / "data" / "raw"
OUTPUT = BASE / "wp1_output"

OUTPUT.mkdir(parents=True, exist_ok=True)

# ==================================================
# HELPERS
# ==================================================

def norm(value):
    return re.sub(r"[^a-z0-9]", "", str(value).lower())


def find_col(df, names):
    lookup = {norm(c): c for c in df.columns}
    for name in names:
        if norm(name) in lookup:
            return lookup[norm(name)]
    return None


def infer_type(s):
    x = s.dropna()

    if len(x) == 0:
        return "Empty"

    if pd.api.types.is_numeric_dtype(s):
        return "Numeric"

    if pd.api.types.is_bool_dtype(s):
        return "Boolean"

    if pd.to_numeric(x, errors="coerce").notna().mean() > .90:
        return "Numeric-like"

    if pd.to_datetime(
        x, errors="coerce", format="mixed"
    ).notna().mean() > .90:
        return "Date-like"

    return "String"


def add_issue(file, issue, count, impact, examples):
    if count:
        issues.append({
            "File": file,
            "Issue": issue,
            "Affected Rows": int(count),
            "Business Impact": impact,
            "Examples": str(examples)[:350]
        })


# ==================================================
# LOAD SOURCE FILES
# ==================================================

if not SOURCE.exists():
    raise FileNotFoundError(f"Folder not found: {SOURCE}")

files = [
    p for p in SOURCE.rglob("*")
    if p.is_file() and p.suffix.lower() in [".csv", ".jsonl"]
]

if not files:
    raise ValueError("No CSV or JSONL source files found.")

inventory = []
profiles = []
issues = []
json_errors = []
data = {}

for path in files:

    print("Processing:", path.name)

    try:
        if path.suffix.lower() == ".csv":
            df = pd.read_csv(path, low_memory=False)
            bad = []

        else:
            records = []

            with open(path, encoding="utf-8-sig") as f:
                for line_no, line in enumerate(f, 1):
                    if not line.strip():
                        continue
                    try:
                        records.append(json.loads(line))
                    except Exception as e:
                        bad.append({
                            "File": path.name,
                            "Line": line_no,
                            "Error": str(e),
                            "Sample": line[:200]
                        })

            df = pd.json_normalize(records)

            json_errors.extend(bad)

        data[path.name] = df

        inventory.append({
            "File": path.name,
            "Format": path.suffix,
            "Size KB": round(path.stat().st_size / 1024, 2),
            "Rows": len(df),
            "Columns": len(df.columns),
            "Column Names": ", ".join(map(str, df.columns)),
            "Status": "PROFILED"
        })

        # Column profile
        for col in df.columns:
            profiles.append({
                "File": path.name,
                "Column": col,
                "Inferred Type": infer_type(df[col]),
                "Null Count": int(df[col].isna().sum()),
                "Null Rate %": round(df[col].isna().mean() * 100, 2),
                "Distinct Values": int(df[col].nunique())
            })

        # 1. Exact duplicate rows
        dup = df.duplicated().sum()

        add_issue(
            path.name, "Exact duplicate rows", dup,
            "May inflate transaction and reporting totals.",
            df[df.duplicated(keep=False)].head(3).to_dict("records")
        )

        # 2. Missing values
        missing = df.isna().any(axis=1).sum()

        add_issue(
            path.name, "Rows with missing values", missing,
            "Incomplete data can cause failed joins or incorrect reports.",
            df[df.isna().any(axis=1)].head(3).to_dict("records")
        )

        # 3. Malformed JSON
        add_issue(
            path.name, "Malformed JSON records", len(bad),
            "Events cannot be parsed correctly.",
            bad[:3]
        )

        # Sales-specific checks
        if "sales" in path.name.lower():

            qty = find_col(df, ["Qty", "Quantity"])
            price = find_col(df, ["UnitPrice", "Price"])
            discount = find_col(
                df, ["Discount", "DiscountPct", "DiscountPercent"]
            )
            date = find_col(
                df, ["TransactionTS", "BillDate", "SalesDate", "TransactionDate", "Date"]
            )

            bill = find_col(df, ["BillID", "TransactionID"])
            store = find_col(df, ["StoreID"])
            product = find_col(df, ["ProductID"])

            # 4. Missing business keys
            keys = [c for c in [bill, store, product] if c]

            if keys:
                mask = df[keys].isna().any(axis=1)
                add_issue(
                    path.name, "Missing transaction/store/product key",
                    mask.sum(),
                    "Records may not be uniquely identified or joined.",
                    df[mask].head(3).to_dict("records")
                )

            # 5. Negative or zero quantity
            if qty:
                values = pd.to_numeric(df[qty], errors="coerce")
                mask = values <= 0

                add_issue(
                    path.name, "Zero or negative quantity", mask.sum(),
                    "Distorts sales volume.",
                    df[mask].head(3).to_dict("records")
                )

            # 6. Invalid price
            if price:
                values = pd.to_numeric(df[price], errors="coerce")
                mask = values <= 0

                add_issue(
                    path.name, "Zero or negative price", mask.sum(),
                    "Can produce incorrect revenue.",
                    df[mask].head(3).to_dict("records")
                )

            # 7. Invalid discount
            if discount:
                values = pd.to_numeric(df[discount], errors="coerce")
                mask = (values < 0) | (values > 1)

                add_issue(
                    path.name, "Discount outside 0 to 1",
                    mask.sum(),
                    "Can calculate incorrect net sales.",
                    df[mask].head(3).to_dict("records")
                )

            # 8. Invalid date
            if date:
                parsed = pd.to_datetime(
                    df[date], errors="coerce", format="mixed"
                )
                mask = df[date].notna() & parsed.isna()

                add_issue(
                    path.name, "Invalid sales date", mask.sum(),
                    "Can place transactions in incorrect reporting periods.",
                    df[mask].head(3).to_dict("records")
                )

            # 9. Repeated transaction ID candidates
            if bill:
                mask = (
                    df[bill].notna()
                    & df[bill].duplicated(keep=False)
                )

                add_issue(
                    path.name, "Repeated transaction ID candidates",
                    mask.sum(),
                    "May indicate duplicate transactions; confirm event grain.",
                    df[mask].head(3).to_dict("records")
                )

            # Compare recorded amounts with the line-level calculations.
            gross = find_col(df, ["GrossAmount"])
            net = find_col(df, ["NetAmount"])
            if qty and price and gross:
                q = pd.to_numeric(df[qty], errors="coerce")
                p = pd.to_numeric(df[price], errors="coerce")
                g = pd.to_numeric(df[gross], errors="coerce")
                mask = (g - q * p).abs() > 0.011
                add_issue(
                    path.name, "Gross amount mismatch", mask.sum(),
                    "Recorded gross sales differ from quantity times unit price.",
                    df[mask].head(3).to_dict("records")
                )

            if net and gross and discount:
                n = pd.to_numeric(df[net], errors="coerce")
                g = pd.to_numeric(df[gross], errors="coerce")
                d = pd.to_numeric(df[discount], errors="coerce")
                mask = (n - g * (1 - d)).abs() > 0.011
                add_issue(
                    path.name, "Net amount mismatch", mask.sum(),
                    "Recorded net sales differ from gross less discount.",
                    df[mask].head(3).to_dict("records")
                )

    except Exception as e:
        inventory.append({
            "File": path.name,
            "Format": path.suffix,
            "Size KB": round(path.stat().st_size / 1024, 2),
            "Rows": 0,
            "Columns": 0,
            "Column Names": "",
            "Status": "ERROR: " + str(e)
        })


# ==================================================
# MASTER DATA CHECKS
# ==================================================

master_keys = {
    "customers": ["CustomerID"],
    "products": ["ProductID"],
    "stores": ["StoreID"],
    "suppliers": ["SupplierID"]
}

for filename, df in data.items():

    for master, candidates in master_keys.items():

        if master in filename.lower():

            key = find_col(df, candidates)

            if key:

                # Missing master key
                mask = df[key].isna()

                add_issue(
                    filename, "Missing master business key",
                    mask.sum(),
                    "Master records cannot be reliably linked.",
                    df[mask].head(3).to_dict("records")
                )

                # Duplicate master key
                mask = (
                    df[key].notna()
                    & df[key].duplicated(keep=False)
                )

                add_issue(
                    filename, "Duplicate master business key",
                    mask.sum(),
                    "Can create ambiguous dimension joins.",
                    df[mask].head(3).to_dict("records")
                )


# ==================================================
# REFERENTIAL INTEGRITY AND CROSS-FILE CHECKS
# ==================================================

reference_keys = {
    "store_id": ("stores.csv", "StoreID"),
    "product_id": ("products.csv", "ProductID"),
    "customer_id": ("customers.csv", "CustomerID"),
    "supplier_id": ("suppliers.csv", "SupplierID"),
}

for filename, df in data.items():
    for field, (master_file, master_key) in reference_keys.items():
        if filename == master_file or master_file not in data:
            continue
        # Product updates describe new versions of existing products.
        col = find_col(df, [field])
        ref_col = find_col(data[master_file], [master_key])
        if col and ref_col:
            valid = data[master_file][ref_col].dropna()
            mask = df[col].notna() & ~df[col].isin(valid)
            add_issue(
                filename, f"Unknown {field}", mask.sum(),
                f"Values do not match {master_file}; joins may fail.",
                df[mask].head(3).to_dict("records")
            )

sales_ids = []
for filename, df in data.items():
    if "sales" in filename.lower():
        transaction = find_col(df, ["TransactionID", "BillID"])
        if transaction:
            sales_ids.append(pd.DataFrame({
                "TransactionID": df[transaction],
                "Source": filename
            }))

if sales_ids:
    combined = pd.concat(sales_ids, ignore_index=True)
    source_counts = combined.groupby("TransactionID")["Source"].transform("nunique")
    cross_file = combined[combined["TransactionID"].notna() & (source_counts > 1)]
    add_issue(
        "All sales files", "Transaction IDs repeated across files", len(cross_file),
        "Review transaction grain and duplicates across source files.",
        cross_file.head(3).to_dict("records")
    )

# ==================================================
# BUSINESS KEYS, GRAIN AND LINEAGE
# ==================================================

lineage = pd.DataFrame([
    ["Sales CSV files", "transaction_id (candidate)",
     "One sales transaction line", "FACT_SALES",
     "Validate, deduplicate, calculate net sales"],

    ["customers.csv", "CustomerID",
     "One customer", "DIM_CUSTOMER",
     "Validate and standardize customer attributes"],

    ["products.csv", "ProductID",
     "One product version", "DIM_PRODUCT",
     "Product SCD Type 2"],

    ["stores.csv", "StoreID",
     "One store", "DIM_STORE",
     "Validate store master"],

    ["suppliers.csv", "SupplierID",
     "One supplier", "DIM_SUPPLIER",
     "Validate supplier master"],

    ["inventory_movements.csv", "MovementID (verify)",
     "One inventory movement", "FACT_INVENTORY_MOVEMENT",
     "Validate movement and stock quantity"],

    ["customer_activity.jsonl", "EventID (verify)",
     "One customer activity event", "FACT_CUSTOMER_ACTIVITY",
     "Parse and flatten JSON"],

    ["products_update_20261016.csv", "product_id + effective_from",
     "One product change event", "DIM_PRODUCT",
     "Create SCD Type 2 version"]
], columns=[
    "Source", "Candidate Business Key", "Event Grain",
    "Target", "Transformation"
])


# ==================================================
# EXPORT EXCEL
# ==================================================

inv = pd.DataFrame(inventory)
prof = pd.DataFrame(profiles)
issue_df = pd.DataFrame(issues)
json_df = pd.DataFrame(json_errors)

excel_file = OUTPUT / "RETAILX_WP1_Data.xlsx"

with pd.ExcelWriter(excel_file, engine="openpyxl") as writer:
    inv.to_excel(writer, sheet_name="File Inventory", index=False)
    prof.to_excel(writer, sheet_name="Column Profile", index=False)
    issue_df.to_excel(writer, sheet_name="Quality Issues", index=False)
    lineage.to_excel(writer, sheet_name="Keys and Lineage", index=False)
    json_df.to_excel(writer, sheet_name="JSON Errors", index=False)


# ==================================================
# SUMMARY
# ==================================================

summary = {
    "Report": "RETAILX WP1 Data Investigation",
    "Generated At": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    "Files Found": len(files),
    "Files Successfully Profiled": int(
        (inv["Status"] == "PROFILED").sum()
    ),
    "Files With Errors": int(
        inv["Status"].astype(str).str.startswith("ERROR").sum()
    ),
    "Total Source Rows": int(inv["Rows"].sum()),
    "Quality Issue Categories Detected": int(
        issue_df["Issue"].nunique()
    ) if not issue_df.empty else 0,
    "Total Issue Observations": int(
        issue_df["Affected Rows"].sum()
    ) if not issue_df.empty else 0
}

with open(OUTPUT / "RETAILX_WP1_Summary.json", "w") as f:
    json.dump(summary, f, indent=4)


# ==================================================
# GENERATE PDF REPORT
# ==================================================

pdf_file = OUTPUT / "RETAILX_WP1_Final_Report.pdf"

styles = getSampleStyleSheet()

doc = SimpleDocTemplate(
    str(pdf_file),
    pagesize=landscape(A4),
    rightMargin=30,
    leftMargin=30,
    topMargin=35,
    bottomMargin=30
)

story = []

story.append(Paragraph(
    "RETAILX - ENTERPRISE DATA ENGINEERING",
    styles["Title"]
))

story.append(Paragraph(
    "WP1: Data Investigation and Data Quality Report",
    styles["Heading1"]
))

story.append(Spacer(1, 15))

story.append(Paragraph(
    "This report was automatically generated by Python and Pandas. "
    "Original source files were read only and were not modified.",
    styles["BodyText"]
))

story.append(Spacer(1, 15))

story.append(Paragraph("1. Executive Summary", styles["Heading1"]))

summary_data = [["Metric", "Result"]] + [
    [str(k), str(v)] for k, v in summary.items()
]

table = Table(summary_data, colWidths=[250, 300], repeatRows=1)

table.setStyle(TableStyle([
    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#243B53")),
    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
    ("PADDING", (0, 0), (-1, -1), 6),
    ("VALIGN", (0, 0), (-1, -1), "TOP")
]))

story.append(table)
story.append(Spacer(1, 20))


def add_pdf_table(title, df, max_rows=100):
    story.append(Paragraph(title, styles["Heading1"]))

    if df.empty:
        story.append(Paragraph(
            "No records available.",
            styles["BodyText"]
        ))
        story.append(Spacer(1, 12))
        return

    display = df.head(max_rows).fillna("").astype(str)

    rows = [list(display.columns)]

    for row in display.values.tolist():
        rows.append([
            Paragraph(escape(str(value)[:180]), styles["BodyText"])
            for value in row
        ])

    available_width = landscape(A4)[0] - 60
    col_width = available_width / len(display.columns)

    t = Table(
        rows,
        colWidths=[col_width] * len(display.columns),
        repeatRows=1
    )

    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#243B53")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("FONTSIZE", (0, 0), (-1, -1), 7),
        ("PADDING", (0, 0), (-1, -1), 4)
    ]))

    story.append(t)

    if len(df) > max_rows:
        story.append(Paragraph(
            f"Showing first {max_rows} rows. "
            "See Excel report for complete details.",
            styles["Italic"]
        ))

    story.append(Spacer(1, 15))


add_pdf_table("2. Source File Inventory", inv)
add_pdf_table("3. Column Profile and Null Rates", prof)
add_pdf_table("4. Detected Data Quality Issues", issue_df)
add_pdf_table("5. Business Keys, Event Grain and Lineage", lineage)
add_pdf_table("6. Malformed JSON Records", json_df)

story.append(Paragraph(
    "7. Investigation Notes and Limitations",
    styles["Heading1"]
))

notes = [
    "Business keys shown as candidates must be verified against the source data dictionary.",
    "Repeated transaction IDs are not automatically treated as duplicate transactions; "
    "the transaction-line grain must first be confirmed.",
    "Only detected issues are reported. A missing issue category does not prove "
    "that the corresponding data is valid.",
    "Foreign-key checks compare non-null IDs against the available master files. "
    "Inventory stock balances and valid channel values require additional business-rule checks.",
    "The suspicious sales_31-31-2026.csv file is included in profiling "
    "and should be reviewed before quarantine decisions."
]

for note in notes:
    story.append(Paragraph("• " + note, styles["BodyText"]))
    story.append(Spacer(1, 6))

doc.build(story)

print("\n======================================")
print("       WP1 REPORT GENERATED")
print("======================================")
print("PDF:", pdf_file)
print("Excel:", excel_file)
print("Summary:", OUTPUT / "RETAILX_WP1_Summary.json")
print(json.dumps(summary, indent=4))
