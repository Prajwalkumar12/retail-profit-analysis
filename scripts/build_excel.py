"""Builds excel/Zenvy_Sales_Profit_Analysis.xlsx — every metric is a live Excel formula."""
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.worksheet.table import Table, TableStyleInfo
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.formatting.rule import ColorScaleRule, DataBarRule, CellIsRule
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.utils import get_column_letter as L

D = "data/clean/"
orders = pd.read_csv(D+"orders.csv"); items = pd.read_csv(D+"order_items.csv")
prod = pd.read_csv(D+"products.csv"); cust = pd.read_csv(D+"customers.csv"); ret = pd.read_csv(D+"returns.csv")
lines = items.merge(orders, on="order_id")[["order_id","line_no","order_date","customer_id","product_id","quantity",
          "unit_price","discount_pct","shipping_cost","ship_mode","sales_channel"]]
lines["order_date"] = pd.to_datetime(lines.order_date)
N = len(lines)+1            # last data row on Sales_Data
NC, NP, NR = len(cust)+1, len(prod)+1, len(ret)+1

NAVY, TEAL, GREY = "1F3864", "2E75B6", "F2F2F2"
H = Font(bold=True, color="FFFFFF"); HF = PatternFill("solid", fgColor=NAVY)
TITLE = Font(bold=True, size=16, color=NAVY); SUB = Font(italic=True, color="595959")
INPUT = PatternFill("solid", fgColor="FFF2CC"); thin = Side(style="thin", color="BFBFBF")
BOX = Border(left=thin, right=thin, top=thin, bottom=thin)
INR = '₹#,##0;[Red]-₹#,##0'; INRL = '₹#,##0.0,,"L";[Red]-₹#,##0.0,,"L"'; PCT = '0.0%;[Red]-0.0%'

wb = Workbook()
def sheet(name, title=None, subtitle=None):
    ws = wb.create_sheet(name)
    if title:
        ws["B2"] = title; ws["B2"].font = TITLE
        if subtitle: ws["B3"] = subtitle; ws["B3"].font = SUB
    ws.sheet_view.showGridLines = False
    return ws
def header(ws, row, col, labels):
    for i, t in enumerate(labels):
        c = ws.cell(row, col+i, t); c.font = H; c.fill = HF; c.alignment = Alignment(horizontal="center", wrap_text=True); c.border = BOX
def add_table(ws, df, name, style="TableStyleMedium2"):
    ws.append(list(df.columns))
    for r in df.itertuples(index=False): ws.append(list(r))
    t = Table(displayName=name, ref=f"A1:{L(df.shape[1])}{len(df)+1}")
    t.tableStyleInfo = TableStyleInfo(name=style, showRowStripes=True); ws.add_table(t)
    for i in range(1, df.shape[1]+1): ws.column_dimensions[L(i)].width = 16
    ws.freeze_panes = "A2"

# ---------------- Lookup sheets ----------------
wsP = wb.create_sheet("Products");  add_table(wsP, prod, "tblProducts")
wsC = wb.create_sheet("Customers"); add_table(wsC, cust, "tblCustomers")
wsR = wb.create_sheet("Returns");   add_table(wsR, ret, "tblReturns")
# Customers: order count + repeat flag (helper columns)
wsC["I1"], wsC["J1"] = "orders_count", "is_repeat"
for r in range(2, NC+1):
    wsC[f"I{r}"] = f'=COUNTIFS(Sales_Data!$D$2:$D${N},A{r},Sales_Data!$B$2:$B${N},1)'
    wsC[f"J{r}"] = f'=IF(I{r}>1,1,0)'
wsC.tables["tblCustomers"].ref = f"A1:J{NC}"
for col in "IJ": wsC.column_dimensions[col].width = 14

# ---------------- Sales_Data (fact) with calculated columns ----------------
ws = wb.create_sheet("Sales_Data", 0)
base_cols = list(lines.columns)
calc = ["year","month","category","region","acquisition_channel","unit_cost","is_returned","discount_band","gross_sales","net_sales","profit"]
ws.append(base_cols + calc)
for i, r in enumerate(lines.itertuples(index=False), start=2):
    ws.append([*r[:2], r[2].to_pydatetime(), *r[3:]] + [
        f"=YEAR(C{i})",
        f'=TEXT(C{i},"yyyy-mm")',
        f"=_xlfn.XLOOKUP(E{i},Products!$A$2:$A${NP},Products!$C$2:$C${NP},\"Not found\")",
        f"=_xlfn.XLOOKUP(D{i},Customers!$A$2:$A${NC},Customers!$E$2:$E${NC},\"Not found\")",
        f"=INDEX(Customers!$H$2:$H${NC},MATCH(D{i},Customers!$A$2:$A${NC},0))",
        f"=_xlfn.XLOOKUP(E{i},Products!$A$2:$A${NP},Products!$F$2:$F${NP})",
        f"=IF(COUNTIFS(Returns!$A$2:$A${NR},A{i},Returns!$B$2:$B${NR},B{i})>0,1,0)",
        f'=_xlfn.IFS(H{i}=0,"0%",H{i}<=0.15,"1-15%",H{i}<0.25,"16-24%",TRUE,"25%+")',
        f"=F{i}*G{i}",
        f"=IF(R{i}=1,0,T{i}*(1-H{i}))",
        f"=IF(R{i}=1,-2*I{i},U{i}-F{i}*Q{i}-I{i})",
    ])
t = Table(displayName="tblSales", ref=f"A1:V{N}"); t.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
ws.add_table(t); ws.freeze_panes = "A2"
for i in range(1, 23): ws.column_dimensions[L(i)].width = 14
for r in range(2, N+1):
    ws[f"C{r}"].number_format = "dd-mmm-yyyy"; ws[f"H{r}"].number_format = "0%"
    for c in "GITUV": ws[f"{c}{r}"].number_format = '#,##0;[Red]-#,##0'
# named-style shortcuts for formulas
S = lambda c: f"Sales_Data!${c}$2:${c}${N}"
YR, MON, CAT, REG, ACQ, RET, BAND, NET, PRF, DISC, OID, LN = (S(c) for c in "LMNOPRSUVHAB")

# ---------------- Analysis ----------------
wa = sheet("Analysis", "Profit Diagnosis — Analysis Tables", "All values are SUMIFS / COUNTIFS / AVERAGEIFS formulas on Sales_Data")
r0 = 5
wa.cell(r0, 2, "1) Category performance: 2024 vs 2025").font = Font(bold=True, size=12, color=TEAL)
header(wa, r0+1, 2, ["Category","Revenue 2024","Revenue 2025","Revenue YoY","Profit 2024","Profit 2025","Margin 2024","Margin 2025","Profit change","Share of decline"])
cats = ["Electronics","Furniture","Fashion","Home & Kitchen","Beauty"]
for k, cname in enumerate(cats):
    r = r0+2+k; wa.cell(r, 2, cname)
    wa.cell(r, 3, f"=SUMIFS({NET},{CAT},$B{r},{YR},2024)"); wa.cell(r, 4, f"=SUMIFS({NET},{CAT},$B{r},{YR},2025)")
    wa.cell(r, 5, f"=IFERROR(D{r}/C{r}-1,0)")
    wa.cell(r, 6, f"=SUMIFS({PRF},{CAT},$B{r},{YR},2024)"); wa.cell(r, 7, f"=SUMIFS({PRF},{CAT},$B{r},{YR},2025)")
    wa.cell(r, 8, f"=IFERROR(F{r}/C{r},0)"); wa.cell(r, 9, f"=IFERROR(G{r}/D{r},0)")
    wa.cell(r, 10, f"=G{r}-F{r}"); wa.cell(r, 11, f"=J{r}/$J${r0+7}")
rt = r0+7; wa.cell(rt, 2, "Total").font = Font(bold=True)
for c in (3,4,6,7,10): wa.cell(rt, c, f"=SUM({L(c)}{r0+2}:{L(c)}{rt-1})").font = Font(bold=True)
wa.cell(rt, 5, f"=D{rt}/C{rt}-1"); wa.cell(rt, 8, f"=F{rt}/C{rt}"); wa.cell(rt, 9, f"=G{rt}/D{rt}"); wa.cell(rt, 11, f"=SUM(K{r0+2}:K{rt-1})")
for r in range(r0+2, rt+1):
    for c in (3,4,6,7,10): wa.cell(r, c).number_format = INRL
    for c in (5,8,9,11): wa.cell(r, c).number_format = PCT
wa.conditional_formatting.add(f"I{r0+2}:I{rt-1}", ColorScaleRule(start_type="min", start_color="F8696B", mid_type="percentile", mid_value=50, mid_color="FFEB84", end_type="max", end_color="63BE7B"))
wa.conditional_formatting.add(f"K{r0+2}:K{rt-1}", DataBarRule(start_type="num", start_value=0, end_type="max", color="F8696B"))

r1 = rt+3
wa.cell(r1, 2, "2) Discount band economics (both years)").font = Font(bold=True, size=12, color=TEAL)
header(wa, r1+1, 2, ["Discount band","Order lines","Revenue","Profit","Margin","Return rate"])
for k, b in enumerate(["0%","1-15%","16-24%","25%+"]):
    r = r1+2+k; wa.cell(r, 2, b)
    wa.cell(r, 3, f"=COUNTIFS({BAND},B{r})"); wa.cell(r, 4, f"=SUMIFS({NET},{BAND},B{r})")
    wa.cell(r, 5, f"=SUMIFS({PRF},{BAND},B{r})"); wa.cell(r, 6, f"=E{r}/D{r}")
    wa.cell(r, 7, f"=AVERAGEIFS({RET},{BAND},B{r})")
    for c in (4,5): wa.cell(r, c).number_format = INRL
    for c in (6,7): wa.cell(r, c).number_format = PCT
    wa.cell(r, 3).number_format = "#,##0"
wa.conditional_formatting.add(f"F{r1+2}:F{r1+5}", ColorScaleRule(start_type="min", start_color="F8696B", end_type="max", end_color="63BE7B"))
wa.conditional_formatting.add(f"G{r1+2}:G{r1+5}", DataBarRule(start_type="min", end_type="max", color="ED7D31"))

r2 = r1+8
wa.cell(r2, 2, "3) Region: profit change and deep-discount exposure").font = Font(bold=True, size=12, color=TEAL)
header(wa, r2+1, 2, ["Region","Profit 2024","Profit 2025","Profit change %","25%+ lines share 2025","Margin 2025"])
for k, g in enumerate(["North","South","East","West"]):
    r = r2+2+k; wa.cell(r, 2, g)
    wa.cell(r, 3, f"=SUMIFS({PRF},{REG},B{r},{YR},2024)"); wa.cell(r, 4, f"=SUMIFS({PRF},{REG},B{r},{YR},2025)")
    wa.cell(r, 5, f"=D{r}/C{r}-1")
    wa.cell(r, 6, f'=COUNTIFS({REG},B{r},{YR},2025,{BAND},"25%+")/COUNTIFS({REG},B{r},{YR},2025)')
    wa.cell(r, 7, f"=D{r}/SUMIFS({NET},{REG},B{r},{YR},2025)")
    for c in (3,4): wa.cell(r, c).number_format = INRL
    for c in (5,6,7): wa.cell(r, c).number_format = PCT
wa.conditional_formatting.add(f"E{r2+2}:E{r2+5}", CellIsRule(operator="lessThan", formula=["-0.5"], fill=PatternFill("solid", fgColor="F8CBAD"), font=Font(bold=True, color="9C0006")))

r3 = r2+8
wa.cell(r3, 2, "4) Customer quality by acquisition channel").font = Font(bold=True, size=12, color=TEAL)
header(wa, r3+1, 2, ["Acquisition channel","Customers","Repeat customers","Repeat rate","Avg orders / customer","Profit per customer"])
CA, CO, CR = f"Customers!$H$2:$H${NC}", f"Customers!$I$2:$I${NC}", f"Customers!$J$2:$J${NC}"
for k, a in enumerate(["Mega Sale Promo","Organic","Paid Ads","Referral"]):
    r = r3+2+k; wa.cell(r, 2, a)
    wa.cell(r, 3, f"=COUNTIFS({CA},B{r})"); wa.cell(r, 4, f"=SUMIFS({CR},{CA},B{r})")
    wa.cell(r, 5, f"=D{r}/C{r}"); wa.cell(r, 6, f"=AVERAGEIFS({CO},{CA},B{r})")
    wa.cell(r, 7, f"=SUMIFS({PRF},{ACQ},B{r})/C{r}")
    wa.cell(r, 5).number_format = PCT; wa.cell(r, 6).number_format = "0.00"; wa.cell(r, 7).number_format = INR
wa.conditional_formatting.add(f"E{r3+2}:E{r3+5}", ColorScaleRule(start_type="min", start_color="F8696B", end_type="max", end_color="63BE7B"))

r4 = r3+8
wa.cell(r4, 2, "5) Monthly trend").font = Font(bold=True, size=12, color=TEAL)
header(wa, r4+1, 2, ["Month","Revenue","Profit","Margin","Revenue MoM","25%+ revenue share"])
months = pd.period_range("2024-01", "2025-12", freq="M").strftime("%Y-%m")
for k, m in enumerate(months):
    r = r4+2+k; wa.cell(r, 2, m)
    wa.cell(r, 3, f"=SUMIFS({NET},{MON},B{r})"); wa.cell(r, 4, f"=SUMIFS({PRF},{MON},B{r})"); wa.cell(r, 5, f"=D{r}/C{r}")
    wa.cell(r, 6, "" if k == 0 else f"=C{r}/C{r-1}-1")
    wa.cell(r, 7, f'=SUMIFS({NET},{MON},B{r},{BAND},"25%+")/C{r}')
    for c in (3,4): wa.cell(r, c).number_format = INRL
    for c in (5,6,7): wa.cell(r, c).number_format = PCT
MT0, MT1 = r4+2, r4+1+len(months)
wa.conditional_formatting.add(f"E{MT0}:E{MT1}", ColorScaleRule(start_type="min", start_color="F8696B", mid_type="percentile", mid_value=50, mid_color="FFEB84", end_type="max", end_color="63BE7B"))
wa.column_dimensions["A"].width = 3; wa.column_dimensions["B"].width = 22
for c in range(3, 12): wa.column_dimensions[L(c)].width = 15

# ---------------- Dashboard ----------------
wd = sheet("Dashboard", "Zenvy Retail — Sales & Profit Dashboard", "Pick a Year and Region in the yellow cells; every number and the category chart update.")
wd["B5"], wd["B6"] = "Year", "Region"
wd["C5"], wd["C6"] = 2025, "All"
for c in ("C5","C6"): wd[c].fill = INPUT; wd[c].font = Font(bold=True); wd[c].border = BOX
dv1 = DataValidation(type="list", formula1='"All,2024,2025"'); dv2 = DataValidation(type="list", formula1='"All,North,South,East,West"')
wd.add_data_validation(dv1); wd.add_data_validation(dv2); dv1.add("C5"); dv2.add("C6")
YC = 'IF($C$5="All",">0",$C$5)'; RC = 'IF($C$6="All","*",$C$6)'
kpis = [("Revenue", f"=SUMIFS({NET},{YR},{YC},{REG},{RC})", INRL),
        ("Profit", f"=SUMIFS({PRF},{YR},{YC},{REG},{RC})", INRL),
        ("Profit margin", "=IFERROR(D10/B10,0)", PCT),
        ("Orders", f"=COUNTIFS({YR},{YC},{REG},{RC},{LN},1)", "#,##0"),
        ("Avg order value", "=IFERROR(B10/B13,0)", INR),
        ("Return rate", f"=AVERAGEIFS({RET},{YR},{YC},{REG},{RC})", PCT)]
for k, (lab, f, fmt) in enumerate(kpis):          # 2 rows x 3 KPI cards in columns B, D, F
    col, row = 2 + 2*(k % 3), 9 + 3*(k // 3)
    lc = wd.cell(row, col, lab); lc.font = Font(bold=True, color="FFFFFF"); lc.fill = PatternFill("solid", fgColor=TEAL)
    vc = wd.cell(row+1, col, f); vc.number_format = fmt; vc.font = Font(bold=True, size=18, color=NAVY); vc.fill = PatternFill("solid", fgColor=GREY)
    for rr in (row, row+1): wd.cell(rr, col).alignment = Alignment(horizontal="center"); wd.cell(rr, col).border = BOX
for c in "BCDEFG": wd.column_dimensions[c].width = 18
wd.column_dimensions["A"].width = 3
# chart helper table (driven by selectors)
wd["I5"] = "Chart data (follows selectors)"; wd["I5"].font = Font(bold=True, color=TEAL)
header(wd, 6, 9, ["Category","Revenue","Profit","Margin"])
for k, cname in enumerate(cats):
    r = 7+k; wd.cell(r, 9, cname)
    wd.cell(r, 10, f"=SUMIFS({NET},{CAT},I{r},{YR},{YC},{REG},{RC})").number_format = INRL
    wd.cell(r, 11, f"=SUMIFS({PRF},{CAT},I{r},{YR},{YC},{REG},{RC})").number_format = INRL
    wd.cell(r, 12, f"=IFERROR(K{r}/J{r},0)").number_format = PCT
header(wd, 13, 9, ["Discount band","Margin","Return rate"])
for k, b in enumerate(["0%","1-15%","16-24%","25%+"]):
    r = 14+k; wd.cell(r, 9, b)
    wd.cell(r, 10, f"=IFERROR(SUMIFS({PRF},{BAND},I{r},{YR},{YC},{REG},{RC})/SUMIFS({NET},{BAND},I{r},{YR},{YC},{REG},{RC}),0)").number_format = PCT
    wd.cell(r, 11, f"=IFERROR(AVERAGEIFS({RET},{BAND},I{r},{YR},{YC},{REG},{RC}),0)").number_format = PCT
for c in "IJKL": wd.column_dimensions[c].width = 15

ch = BarChart(); ch.type = "col"; ch.title = "Revenue vs Profit by Category"; ch.y_axis.title = "₹"
ch.add_data(Reference(wd, min_col=10, max_col=11, min_row=6, max_row=11), titles_from_data=True)
ch.set_categories(Reference(wd, min_col=9, min_row=7, max_row=11)); ch.height, ch.width = 8, 16
wd.add_chart(ch, "B16")
ch2 = BarChart(); ch2.type = "col"; ch2.title = "Margin & Return Rate by Discount Band"
ch2.add_data(Reference(wd, min_col=10, max_col=11, min_row=13, max_row=17), titles_from_data=True)
ch2.set_categories(Reference(wd, min_col=9, min_row=14, max_row=17)); ch2.height, ch2.width = 8, 14; ch2.y_axis.number_format = "0%"
wd.add_chart(ch2, "I19")
ln = LineChart(); ln.title = "Monthly Revenue vs Profit (2024–2025)"
ln.add_data(Reference(wa, min_col=3, max_col=4, min_row=MT0-1, max_row=MT1), titles_from_data=True)
ln.set_categories(Reference(wa, min_col=2, min_row=MT0, max_row=MT1)); ln.height, ln.width = 8, 30
wd.add_chart(ln, "B33")

# ---------------- What-If ----------------
ww = sheet("What_If", "What-If: Cap discounts for 2025", "Change the yellow inputs. Lines discounted above the cap are re-priced at the cap.")
inputs = [("Discount cap", 0.15, "0%"), ("Volume lost on capped lines", 0.30, "0%"), ("Return rate on capped lines", 0.07, "0.0%")]
for k, (lab, v, fmt) in enumerate(inputs):
    ww.cell(5+k, 2, lab); c = ww.cell(5+k, 3, v); c.fill = INPUT; c.number_format = fmt; c.border = BOX; c.font = Font(bold=True)
Q, P_, I_ = S("F"), S("G"), S("I"); COST = S("Q")
scen = (f"SUMIFS({PRF},{YR},2025,{DISC},\"<=\"&{{cap}})+SUMPRODUCT(({YR}=2025)*({DISC}>{{cap}})*(1-{{vol}})*"
        f"((1-{{ret}})*({Q}*{P_}*(1-{{cap}})-{Q}*{COST}-{I_})+{{ret}}*(-2*{I_})))")
ww["B10"] = "Actual 2025 profit";   ww["C10"] = f"=SUMIFS({PRF},{YR},2025)"
ww["B11"] = "Scenario 2025 profit"; ww["C11"] = "=" + scen.format(cap="$C$5", vol="$C$6", ret="$C$7")
ww["B12"] = "Profit uplift";        ww["C12"] = "=C11-C10"
ww["B13"] = "Actual 2025 revenue";  ww["C13"] = f"=SUMIFS({NET},{YR},2025)"
ww["B14"] = "Scenario 2025 revenue"
ww["C14"] = (f"=SUMIFS({NET},{YR},2025,{DISC},\"<=\"&$C$5)+SUMPRODUCT(({YR}=2025)*({DISC}>$C$5)*(1-$C$6)*(1-$C$7)*{Q}*{P_}*(1-$C$5))")
ww["B15"] = "Scenario margin";      ww["C15"] = "=C11/C14"
for r in range(10, 16): ww[f"C{r}"].number_format = INRL; ww[f"B{r}"].font = Font(bold=True)
ww["C15"].number_format = PCT; ww["C12"].font = Font(bold=True, color="00B050", size=13)
ww["B18"] = "Sensitivity: scenario 2025 profit (rows = discount cap, columns = volume lost; return rate from C7)"; ww["B18"].font = Font(bold=True, color=TEAL)
caps, vols = [0.10, 0.15, 0.20, 0.25], [0.10, 0.20, 0.30, 0.40, 0.50]
header(ww, 19, 2, ["Cap \\ Volume lost"] + [f"{int(v*100)}%" for v in vols])
for i, cp in enumerate(caps):
    r = 20+i; c = ww.cell(r, 2, cp); c.number_format = "0%"; c.font = Font(bold=True)
    for j, v in enumerate(vols):
        col = 3+j; ww.cell(19, col).value = v; ww.cell(19, col).number_format = "0%"
        ww.cell(r, col, "=" + scen.format(cap=f"$B{r}", vol=f"{L(col)}$19", ret="$C$7")).number_format = INRL
ww.conditional_formatting.add("C20:G23", ColorScaleRule(start_type="min", start_color="F8696B", mid_type="percentile", mid_value=50, mid_color="FFEB84", end_type="max", end_color="63BE7B"))
ww["B25"] = "Tip: Data ▸ What-If Analysis ▸ Goal Seek — set C11 to 10,000,000 by changing C6 to find the volume loss you can afford."
ww["B25"].font = SUB
ww.column_dimensions["B"].width = 34
for c in "CDEFG": ww.column_dimensions[c].width = 16

# ---------------- Insights ----------------
wi = sheet("Insights", "Key Insights & Recommendations", "Problem: FY2025 revenue grew ~37% but profit fell ~46%. Why?")
text = [
 ("Finding 1 — Deep discounts destroyed margin", "Lines sold at 25%+ discount ran at about −18% margin. They were 26% of 2025 revenue and lost ₹33.6 L. (Analysis §2)"),
 ("Finding 2 — Electronics caused ~80% of the decline", "Electronics revenue grew ~44%, but its margin fell from 12.4% to 0.6%. Furniture accounts for another ~13%. (Analysis §1)"),
 ("Finding 3 — North & West ran the Mega Sale hardest", "About 27% of their 2025 order lines had 25%+ discounts, against ~12% in South/East. Their profit fell by about 70%. (Analysis §3)"),
 ("Finding 4 — Discounts bring returns too", "The return rate doubles from 5.5% (no discount) to 11.9% (25%+). Fashion returns are 14%, mostly 'Wrong Size'. (Analysis §2, SQL R5)"),
 ("Finding 5 — Promo customers don't come back", "Only ~4% of Mega Sale customers bought again, against ~70% for Organic, Paid Ads and Referral. Their average lifetime profit is negative. (Analysis §4)"),
 ("Recommendation 1", "Cap discounts at 15% on Electronics and Furniture. The What-If sheet projects about +₹46 L profit even if 30% of that volume is lost."),
 ("Recommendation 2", "Require approval for regional promotions in North and West. Track margin, not just revenue, as the campaign KPI."),
 ("Recommendation 3", "Add a size guide and fit reviews for Fashion to cut 'Wrong Size' returns."),
 ("Recommendation 4", "Shift acquisition budget from deep-discount promos toward Referral and Organic. These channels have ~70%+ repeat rates."),
]
for k, (h, b) in enumerate(text):
    wi.cell(5+2*k, 2, h).font = Font(bold=True, color=NAVY if k < 5 else "00B050")
    c = wi.cell(6+2*k, 2, b); c.alignment = Alignment(wrap_text=True)
wi.column_dimensions["B"].width = 120

# ---------------- Read Me ----------------
wr = wb["Sheet"]; wr.title = "Read_Me"; wr.sheet_view.showGridLines = False
wr["B2"] = "Zenvy Retail (fictional) — Why is profit falling while sales grow?"; wr["B2"].font = TITLE
rows = [("Sheet", "What it shows / Excel skills used"),
        ("Dashboard", "Interactive KPIs & charts — Data Validation dropdowns, SUMIFS with wildcard criteria, dynamic charts"),
        ("Analysis", "5 diagnostic tables — SUMIFS / COUNTIFS / AVERAGEIFS, YoY %, contribution analysis, conditional formatting"),
        ("What_If", "Discount-cap scenario — SUMPRODUCT array logic, input cells, sensitivity grid, Goal Seek"),
        ("Insights", "Findings and recommendations"),
        ("Sales_Data", "13k order lines (Excel Table) — XLOOKUP, INDEX/MATCH, IFS, COUNTIFS, TEXT, YEAR calculated columns"),
        ("Products / Customers / Returns", "Lookup (dimension) tables; Customers has COUNTIFS helper columns for repeat rate"),
        ("Note", "Requires Excel 2021 / Microsoft 365 (XLOOKUP, IFS). Data is synthetic and created for this portfolio project.")]
for k, (a, b) in enumerate(rows):
    ca, cb = wr.cell(4+k, 2, a), wr.cell(4+k, 3, b)
    if k == 0:
        for c in (ca, cb): c.font = H; c.fill = HF
    elif a in wb.sheetnames:
        ca.hyperlink = f"#'{a}'!A1"; ca.font = Font(color="0563C1", underline="single")
wr.column_dimensions["B"].width = 30; wr.column_dimensions["C"].width = 105

wb._sheets = [wb[n] for n in ["Read_Me","Dashboard","Analysis","What_If","Insights","Sales_Data","Products","Customers","Returns"]]
wb.active = 1
wb.calculation.fullCalcOnLoad = True
wb.save("excel/Zenvy_Sales_Profit_Analysis.xlsx"); print("saved", N)
