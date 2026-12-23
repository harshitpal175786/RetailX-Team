"""Generate the RETAILX architecture report PDF. Render page 1 for the PNG."""
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import simpleSplit

ROOT = Path(__file__).resolve().parent
W, H = 1100, 760
c = canvas.Canvas(str(ROOT / "RETAILX_Architecture_Report.pdf"), pagesize=(W, H))
navy = "#172B46"
muted = "#526579"

def label(x, y, s, size=12, color=navy, bold=False):
    c.setFillColor(HexColor(color))
    c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
    c.drawString(x, y, s)

def box(x, y, w, h, title, detail, fill, edge):
    c.setFillColor(HexColor(fill))
    c.setStrokeColor(HexColor(edge))
    c.roundRect(x, y, w, h, 9, fill=1, stroke=1)
    label(x+14, y+h-21, title, 15, navy, True)
    label(x+14, y+13, detail, 11, muted)

def arrow(points, color="#72869A", dashed=False):
    c.setStrokeColor(HexColor(color))
    c.setFillColor(HexColor(color))
    c.setLineWidth(1.5)
    if dashed: c.setDash(4, 3)
    path = c.beginPath()
    path.moveTo(*points[0])
    for p in points[1:]: path.lineTo(*p)
    c.drawPath(path)
    c.setDash()
    import math
    x, y = points[-1]
    a = math.atan2(y-points[-2][1], x-points[-2][0])
    p = c.beginPath()
    p.moveTo(x,y)
    for t in (a+2.6,a-2.6):
        p.lineTo(x+8*math.cos(t),y+8*math.sin(t))
    p.close()
    c.drawPath(p,fill=1,stroke=0)

def header(kicker, title, subtitle):
    c.setFillColor(HexColor("#F7F9FC"))
    c.rect(0,0,W,H,fill=1,stroke=0)
    label(45,725,kicker,11,"#39739B",True)
    label(45,687,title,29,navy,True)
    label(45,664,subtitle,13,muted)

def footer(n):
    label(45,22,"RETAILX  /  Data Engineering",10,muted)
    label(1020,22,str(n),10,muted)

header("01  /  SYSTEM ARCHITECTURE", "RETAILX data platform", 
       "Two processing workstreams share source identity and batch reconciliation.")
box(300,590,500,56,"Source files","Retail CSV datasets and nested customer activity JSONL","#FFFFFF","#A7B6C5")
box(300,520,500,56,"Amazon S3  |  raw","Original files, dataset prefixes and file identity","#E7F1FA","#78A2C5")
arrow([(550,590),(550,576)])
label(48,493,"ORACLE WAREHOUSE",13,"#68498C",True)
label(580,493,"AWS DATA LAKE",13,"#277653",True)
left = [
    ("Python ingestion","Batch manifest and immutable raw landing"),
    ("Oracle PL/SQL quality","Typed staging, rejects and duplicate quarantine"),
    ("Oracle warehouse","Conformed dimensions, SCD2 product and fact_sales"),
    ("SQL analytics and S3 export","Oracle reports and committed sales Parquet candidate"),
]
right = [
    ("AWS Glue / PySpark","Flatten activity JSONL and classify records"),
    ("S3 processed","Accepted, rejected and quarantined activity Parquet"),
    ("Glue Data Catalog","Register activity and Oracle-exported sales partitions"),
    ("Amazon Athena","Query curated sales and activity; reconcile totals"),
]
ys = [426,354,282,210]
for i,y in enumerate(ys):
    box(48,y,475,56,*left[i],"#F0EAF7","#A38ABF")
    box(577,y,475,56,*right[i],"#E7F4EC","#78A98C")
    if i:
        arrow([(285,ys[i-1]),(285,y+56)],"#8665A8")
        arrow([(814,ys[i-1]),(814,y+56)],"#478465")
arrow([(400,520),(285,520),(285,482)],"#8665A8")
arrow([(700,520),(814,520),(814,482)],"#478465")
arrow([(523,238),(550,238),(550,310),(577,310)],"#8665A8",True)
box(48,75,1004,82,"Orchestration and evidence",
    "Step Functions runs Glue and invokes Lambda to verify Athena sales against the export manifest. CloudWatch records execution logs.",
    "#FFF0DE","#C99B63")
label(48,177,"Dashed connection  |  Committed Oracle sales exported to S3 for catalog registration",11,muted)
footer(1)
c.showPage()

def paragraph(x,y,text,width,size=14,leading=20,color=muted):
    for line in simpleSplit(text,"Helvetica",size,width):
        label(x,y,line,size,color)
        y -= leading
    return y

header("02  /  TECHNOLOGY STACK", "Components and responsibilities",
       "The project uses local Oracle processing and an AWS lake exchange.")
stack = [
    ("Python 3.12 / Pandas","Profile schemas, counts, nulls and duplicates. The Python runner coordinates batch ingestion and emits JSON logs."),
    ("Oracle Database / PL/SQL","Append-only raw tables, typed staging, validation, rejects and quarantine. Star schema with product SCD2 and sales facts."),
    ("Oracle SQL","Revenue and customer analytics, ranking, pivots, calendar gaps and execution-plan comparison."),
    ("PySpark / AWS Glue","Flatten nested activity JSONL, validate and deduplicate records, then write classified Parquet to S3."),
    ("Amazon S3 / Glue Catalog","Preserve source files and publish curated Parquet. Catalog tables and partitions expose datasets to Athena."),
    ("Amazon Athena","Query curated sales and activity. Compare decimal sales totals with the committed Oracle export manifest."),
    ("Step Functions / Lambda / CloudWatch","Run the activity job and verification workflow, record execution status and investigate controlled mismatch and recovery."),
    ("unittest / VS Code","Run local validation tests and SQL worksheets. Capture reproducible evidence for the submission."),
]
y=620
for title,body in stack:
    label(48,y,title,16,navy,True)
    y=paragraph(48,y-23,body,990,13,18)-20
footer(2)
c.showPage()

header("03  /  DELIVERY AND CONTROLS","Execution and evidence",
       "Use the same batch identity across ingestion, warehouse and cloud verification.")
sections = [
    ("01  Profile and ingest","Run WP1 profiling, install WP2 once and execute the Python runner. Verify source = accepted + rejected + quarantined and retain rejection reasons."),
    ("02  Build the warehouse","Install WP3 and run the warehouse load. Fact grain is one accepted sales transaction. Verify SCD2 intervals and unknown members, and compare staging and fact revenue exactly."),
    ("03  Analyze and transform","Run WP4 SQL and retain before/after plans. Inventory on-hand needs an opening balance. Run WP5 tests and the local Spark event transformation."),
    ("04  Run the lake workflow","Export committed Oracle sales to S3. Run the Glue activity job, register catalog partitions and query Athena. Use Step Functions and Lambda for verification."),
    ("05  Demonstrate reliability","Run WP7 schema and duplicate checkpoints. Compare Oracle totals before and after. Record a cloud mismatch and recovery with actual execution IDs."),
    ("06  Submit evidence","Keep screenshots, logs, run IDs, cost and cleanup evidence, and individual viva contributions. Cloud deployment and recovery need live evidence."),
]
y=620
for title,body in sections:
    label(48,y,title,17,navy,True)
    y=paragraph(48,y-24,body,990,14,20)-24
label(48,65,"Reference  |  README.md  /  aws/WP6_RUNBOOK.md  /  python/runner/WP7_RUNBOOK.md",12,muted)
footer(3)
c.showPage()
c.save()
