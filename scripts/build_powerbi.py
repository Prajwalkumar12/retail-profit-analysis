"""
Builds a Power BI Project (PBIP) in powerbi/report/:
  Zenvy_Retail.pbip  +  Zenvy_Retail.SemanticModel (TMDL)  +  Zenvy_Retail.Report (PBIR)
Open Zenvy_Retail.pbip in Power BI Desktop and click Refresh.
"""
import json, os, shutil, uuid

ROOT = "powerbi/report"
NAME = "Zenvy_Retail"
DATA = os.path.abspath("data/raw").replace("/", "\\") + "\\"
SM, RP = f"{ROOT}/{NAME}.SemanticModel", f"{ROOT}/{NAME}.Report"
shutil.rmtree(ROOT, ignore_errors=True)

def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
def wjson(path, obj): write(path, json.dumps(obj, indent=2, ensure_ascii=False))
def m_block(code, tabs):                      # indent an M script for TMDL
    return "\n".join("\t" * tabs + line for line in code.strip("\n").split("\n"))
SCH = "https://developer.microsoft.com/json-schemas/fabric"

# ============================ PBIP ============================
wjson(f"{ROOT}/{NAME}.pbip", {"$schema": f"{SCH}/pbip/pbipProperties/1.0.0/schema.json", "version": "1.0",
      "artifacts": [{"report": {"path": f"{NAME}.Report"}}], "settings": {"enableAutoRecovery": True}})
write(f"{ROOT}/.gitignore", "**/.pbi/localSettings.json\n**/.pbi/cache.abf\n")

# ======================= SEMANTIC MODEL (TMDL) =======================
wjson(f"{SM}/definition.pbism", {"$schema": f"{SCH}/item/semanticModel/definitionProperties/1.0.0/schema.json",
      "version": "4.0", "settings": {}})
D = f"{SM}/definition"
write(f"{D}/database.tmdl", "database\n\tcompatibilityLevel: 1567\n")
write(f"{D}/model.tmdl", """model Model
\tculture: en-US
\tdefaultPowerBIDataSourceVersion: powerBI_V3
\tsourceQueryCulture: en-US
\tdataAccessOptions
\t\tlegacyRedirects
\t\treturnErrorValuesAsNull
""")

CSV = 'Csv.Document(File.Contents(FolderPath & "{f}"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv])'
orders_m = f'''let
    Source = {CSV.format(f="orders_raw.csv")},
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Promoted, {{{{"order_date", type date}}}}, "en-US"),
    FixShipMode = Table.TransformColumns(Typed, {{{{"ship_mode", Text.Proper, type text}}}}),
    Deduped = Table.Distinct(FixShipMode)
in
    Deduped'''
returns_m = f'''let
    Source = {CSV.format(f="returns_raw.csv")},
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Promoted, {{{{"line_no", Int64.Type}}, {{"return_date", type date}}}}, "en-US"),
    LineKey = Table.AddColumn(Typed, "line_key", each [order_id] & "-" & Text.From([line_no]), type text)
in
    LineKey'''
write(f"{D}/expressions.tmdl",
      f'expression FolderPath = "{DATA}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n\n'
      f"expression Orders =\n{m_block(orders_m, 2)}\n\n"
      f"expression Returns =\n{m_block(returns_m, 2)}\n")

def table(name, cols, partition, measures=(), extra=""):
    q = lambda s: f"'{s}'" if any(c in s for c in " -%&") else s
    out = [f"table {q(name)}"]
    if extra: out.append(extra)
    out.append("")
    for mname, expr, fmt in measures:
        out.append(f"\tmeasure {q(mname)} = {expr}")
        if fmt: out.append(f"\t\tformatString: {fmt}")
        out.append("")
    for c in cols:
        cname, dtype = c[0], c[1]
        opts = c[2] if len(c) > 2 else {}
        out.append(f"\tcolumn {q(cname)}")
        out.append(f"\t\tdataType: {dtype}")
        for k, v in opts.items():
            out.append(f"\t\t{k}" if v is True else f"\t\t{k}: {v}")
        out.append(f"\t\tsummarizeBy: none")
        if "isNameInferred" not in opts:
            out.append(f"\t\tsourceColumn: {cname}")
        out.append("")
    out.append(partition)
    write(f"{D}/tables/{name}.tmdl", "\n".join(out) + "\n")

def m_partition(name, code):
    return f"\tpartition {name} = m\n\t\tmode: import\n\t\tsource =\n{m_block(code, 4)}\n"

customers_m = f'''let
    Source = {CSV.format(f="customers_raw.csv")},
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Cleaned = Table.TransformColumns(Promoted, {{{{"city", each Text.Proper(Text.Trim(_)), type text}}, {{"customer_name", each Text.Proper(Text.Trim(_)), type text}}}}),
    FixSegment = Table.ReplaceValue(Cleaned, "", "Unknown", Replacer.ReplaceValue, {{"segment"}}),
    FixDate = Table.TransformColumns(FixSegment, {{{{"signup_date", each if Text.Contains(_, "/") then Date.FromText(_, [Format="dd/MM/yyyy"]) else Date.FromText(_, [Format="yyyy-MM-dd"]), type date}}}}),
    Deduped = Table.Distinct(FixDate, {{"customer_id"}})
in
    Deduped'''
table("Customers", [("customer_id","string"),("customer_name","string"),("city","string"),("state","string"),
      ("region","string"),("segment","string"),("signup_date","dateTime",{"formatString":"dd-mmm-yyyy"}),
      ("acquisition_channel","string")], m_partition("Customers", customers_m))

products_m = f'''let
    Source = {CSV.format(f="products_raw.csv")},
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Promoted, {{{{"list_price", Currency.Type}}, {{"unit_cost", Currency.Type}}}}, "en-US")
in
    Typed'''
table("Products", [("product_id","string"),("product_name","string"),("category","string"),("sub_category","string"),
      ("list_price","decimal"),("unit_cost","decimal")], m_partition("Products", products_m))

sales_m = f'''let
    Source = {CSV.format(f="order_items_raw.csv")},
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Promoted, {{{{"line_no", Int64.Type}}, {{"quantity", Int64.Type}}, {{"unit_price", Currency.Type}}, {{"discount_pct", type number}}, {{"shipping_cost", Currency.Type}}}}, "en-US"),
    LineKey = Table.AddColumn(Typed, "line_key", each [order_id] & "-" & Text.From([line_no]), type text),
    MergeOrders = Table.NestedJoin(LineKey, {{"order_id"}}, Orders, {{"order_id"}}, "o", JoinKind.Inner),
    ExpandOrders = Table.ExpandTableColumn(MergeOrders, "o", {{"order_date", "customer_id", "ship_mode", "sales_channel"}}),
    MergeReturns = Table.NestedJoin(ExpandOrders, {{"line_key"}}, Returns, {{"line_key"}}, "r", JoinKind.LeftOuter),
    ExpandReturns = Table.ExpandTableColumn(MergeReturns, "r", {{"return_reason"}}),
    IsReturned = Table.AddColumn(ExpandReturns, "is_returned", each if [return_reason] = null then 0 else 1, Int64.Type),
    Band = Table.AddColumn(IsReturned, "discount_band", each if [discount_pct] = 0 then "0%" else if [discount_pct] <= 0.15 then "1-15%" else if [discount_pct] < 0.25 then "16-24%" else "25%+", type text)
in
    Band'''
table("Sales", [("order_id","string"),("line_no","int64"),("product_id","string"),("quantity","int64"),
      ("unit_price","decimal"),("discount_pct","double",{"formatString":"0%"}),("shipping_cost","decimal"),("line_key","string"),
      ("order_date","dateTime",{"formatString":"dd-mmm-yyyy"}),("customer_id","string"),("ship_mode","string"),
      ("sales_channel","string"),("return_reason","string"),("is_returned","int64"),("discount_band","string")],
      m_partition("Sales", sales_m))

date_dax = ('ADDCOLUMNS(CALENDAR(DATE(2024,1,1), DATE(2025,12,31)), "Year", YEAR([Date]), "Month No", MONTH([Date]), '
            '"Month", FORMAT([Date], "MMM"), "Year-Month", FORMAT([Date], "YYYY-MM"), "Quarter", "Q" & QUARTER([Date]), '
            '"Sale Period", IF(YEAR([Date]) = 2025 && MONTH([Date]) IN {6, 7, 10, 11}, "Mega Sale", "Regular"))')
NI = {"isNameInferred": True}
table("Date", [("Date","dateTime",{"isKey":True,"formatString":"dd-mmm-yyyy","isNameInferred":True,"sourceColumn":"[Date]"}),
      ("Year","int64",{"formatString":"0","isNameInferred":True,"sourceColumn":"[Year]"}),
      ("Month No","int64",{"isNameInferred":True,"sourceColumn":"[Month No]"}),
      ("Month","string",{"sortByColumn":"'Month No'","isNameInferred":True,"sourceColumn":"[Month]"}),
      ("Year-Month","string",{"isNameInferred":True,"sourceColumn":"[Year-Month]"}),
      ("Quarter","string",{"isNameInferred":True,"sourceColumn":"[Quarter]"}),
      ("Sale Period","string",{"isNameInferred":True,"sourceColumn":"[Sale Period]"})],
      f"\tpartition Date = calculated\n\t\tmode: import\n\t\tsource = {date_dax}\n", extra="\tdataCategory: Time")

for pname, lo, hi, step, default in [("Discount Cap", 0.05, 0.40, 0.05, 0.15), ("Volume Loss", 0, 0.60, 0.05, 0.30)]:
    table(pname, [(pname, "double", {"formatString": "0%", "isNameInferred": True, "sourceColumn": f"[{pname}]"})],
          f"\tpartition '{pname}' = calculated\n\t\tmode: import\n\t\tsource = SELECTCOLUMNS(GENERATESERIES({lo}, {hi}, {step}), \"{pname}\", [Value])\n",
          measures=[(f"{pname} Value", f"SELECTEDVALUE('{pname}'[{pname}], {default})", "0%")])

PROFIT_ROW = ("IF(Sales[is_returned] = 1, -2 * Sales[shipping_cost], Sales[quantity] * Sales[unit_price] * (1 - Sales[discount_pct]) "
              "- Sales[quantity] * RELATED(Products[unit_cost]) - Sales[shipping_cost])")
INR, INR0, PCT = '₹#,##0', '#,##0', '0.0%'
measures = [
 ("Gross Sales", "SUMX(Sales, Sales[quantity] * Sales[unit_price])", INR),
 ("Net Sales", "SUMX(Sales, IF(Sales[is_returned] = 1, 0, Sales[quantity] * Sales[unit_price] * (1 - Sales[discount_pct])))", INR),
 ("Profit", f"SUMX(Sales, {PROFIT_ROW})", INR),
 ("Profit Margin %", "DIVIDE([Profit], [Net Sales])", PCT),
 ("Orders", "DISTINCTCOUNT(Sales[order_id])", INR0),
 ("Customers", "DISTINCTCOUNT(Sales[customer_id])", INR0),
 ("Avg Order Value", "DIVIDE([Net Sales], [Orders])", INR),
 ("Return Rate %", "DIVIDE(SUM(Sales[is_returned]), COUNTROWS(Sales))", PCT),
 ("Returned Lines", "SUM(Sales[is_returned])", INR0),
 ("Avg Discount %", "AVERAGE(Sales[discount_pct])", PCT),
 ("Net Sales PY", "CALCULATE([Net Sales], SAMEPERIODLASTYEAR('Date'[Date]))", INR),
 ("Profit PY", "CALCULATE([Profit], SAMEPERIODLASTYEAR('Date'[Date]))", INR),
 ("Net Sales YoY %", "DIVIDE([Net Sales] - [Net Sales PY], [Net Sales PY])", PCT),
 ("Profit YoY %", "DIVIDE([Profit] - [Profit PY], [Profit PY])", PCT),
 ("Profit YTD", "TOTALYTD([Profit], 'Date'[Date])", INR),
 ("Profit 2024", "CALCULATE([Profit], 'Date'[Year] = 2024)", INR),
 ("Profit 2025", "CALCULATE([Profit], 'Date'[Year] = 2025)", INR),
 ("Net Sales 2025", "CALCULATE([Net Sales], 'Date'[Year] = 2025)", INR),
 ("Profit Change 2025 vs 2024", "[Profit 2025] - [Profit 2024]", INR),
 ("Deep Discount Revenue Share %", "DIVIDE(CALCULATE([Net Sales], Sales[discount_band] = \"25%+\"), [Net Sales])", PCT),
 ("Deep Discount Profit", "CALCULATE([Profit], Sales[discount_band] = \"25%+\")", INR),
 ("Repeat Customer Rate %", "VAR c = ADDCOLUMNS(VALUES(Sales[customer_id]), \"@orders\", CALCULATE(DISTINCTCOUNT(Sales[order_id]))) RETURN DIVIDE(COUNTROWS(FILTER(c, [@orders] > 1)), COUNTROWS(c))", PCT),
 ("Profit per Customer", "DIVIDE([Profit], [Customers])", INR),
 ("Scenario Profit 2025", "VAR cap = [Discount Cap Value] VAR loss = [Volume Loss Value] VAR r = 0.07 RETURN CALCULATE(SUMX(Sales, IF(Sales[discount_pct] <= cap, "
   f"{PROFIT_ROW}, (1 - loss) * ((1 - r) * (Sales[quantity] * Sales[unit_price] * (1 - cap) - Sales[quantity] * RELATED(Products[unit_cost]) - Sales[shipping_cost]) + r * (-2 * Sales[shipping_cost])))), 'Date'[Year] = 2025)", INR),
 ("Scenario Profit Uplift", "[Scenario Profit 2025] - [Profit 2025]", INR),
 ("Net Sales 2024", "CALCULATE([Net Sales], 'Date'[Year] = 2024)", INR),
 ("Dashboard Title", "\"FY2025 vs FY2024:   Revenue \" & FORMAT(DIVIDE([Net Sales 2025], [Net Sales 2024]) - 1, \"+0%;-0%\") & \"   |   Profit \" & FORMAT(DIVIDE([Profit 2025], [Profit 2024]) - 1, \"+0%;-0%\") & \"   |   Margin \" & FORMAT(DIVIDE([Profit 2024], [Net Sales 2024]), \"0.0%\") & \" → \" & FORMAT(DIVIDE([Profit 2025], [Net Sales 2025]), \"0.0%\")", None),
]
table("_Measures", [("Dummy", "string", {"isHidden": True})],
      m_partition("_Measures", 'let\n    Source = #table(type table [Dummy = text], {})\nin\n    Source'), measures=measures)

rels = [("Sales.product_id", "Products.product_id"), ("Sales.customer_id", "Customers.customer_id"), ("Sales.order_date", "Date.Date")]
write(f"{D}/relationships.tmdl", "\n".join(f"relationship {uuid.uuid4()}\n\tfromColumn: {a}\n\ttoColumn: {b}\n" for a, b in rels))

# ============================ REPORT (PBIR) ============================
wjson(f"{RP}/definition.pbir", {"$schema": f"{SCH}/item/report/definitionProperties/2.0.0/schema.json", "version": "4.0",
      "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
R = f"{RP}/definition"
wjson(f"{R}/version.json", {"$schema": f"{SCH}/item/report/definition/versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
wjson(f"{R}/report.json", {
    "$schema": f"{SCH}/item/report/definition/report/1.0.0/schema.json",
    "themeCollection": {"baseTheme": {"name": "CY24SU10", "reportVersionAtImport": "5.59", "type": "SharedResources"},
                        "customTheme": {"name": "zenvy_theme.json", "reportVersionAtImport": "5.59", "type": "RegisteredResources"}},
    "layoutOptimization": "None",
    "resourcePackages": [
        {"name": "SharedResources", "type": "SharedResources", "items": [{"name": "CY24SU10", "path": "BaseThemes/CY24SU10.json", "type": "BaseTheme"}]},
        {"name": "RegisteredResources", "type": "RegisteredResources", "items": [{"name": "zenvy_theme.json", "path": "zenvy_theme.json", "type": "CustomTheme"}]}],
    "settings": {"useStylableVisualContainerHeader": True, "defaultDrillFilterOtherVisuals": True, "allowChangeFilterTypes": True,
                 "useEnhancedTooltips": True, "useDefaultAggregateDisplayName": True}})
COLORS = ["#1F3864", "#2E75B6", "#9DC3E6", "#ED7D31", "#C00000", "#70AD47", "#7F7F7F", "#FFC000"]
wjson(f"{RP}/StaticResources/SharedResources/BaseThemes/CY24SU10.json",
      {"name": "CY24SU10", "dataColors": COLORS, "foreground": "#252423", "background": "#FFFFFF", "tableAccent": "#2E75B6"})
write(f"{RP}/StaticResources/RegisteredResources/zenvy_theme.json", open("powerbi/zenvy_theme.json", encoding="utf-8").read())

def fld(ref):
    t, c = ref.split(".", 1)
    if t == "_Measures" or t in ("Discount Cap", "Volume Loss") and c.endswith("Value"):
        return {"Measure": {"Expression": {"SourceRef": {"Entity": t}}, "Property": c}}
    return {"Column": {"Expression": {"SourceRef": {"Entity": t}}, "Property": c}}
def proj(ref):
    return {"field": fld(ref), "queryRef": ref, "nativeQueryRef": ref.split(".", 1)[1]}
def lit(v): return {"expr": {"Literal": {"Value": v}}}

pages, vis_count = [], [0]
def visual(page, vtype, x, y, w, h, roles=None, title=None, objects=None, sort=None):
    vis_count[0] += 1
    name = f"v{vis_count[0]:02d}"
    v = {"visualType": vtype, "drillFilterOtherVisuals": True}
    if roles:
        v["query"] = {"queryState": {role: {"projections": [proj(r) for r in refs]} for role, refs in roles.items()}}
        if sort:
            v["query"]["sortDefinition"] = {"sort": [{"field": fld(sort[0]), "direction": sort[1]}], "isDefaultSort": False}
    if objects: v["objects"] = objects
    if title:
        v["visualContainerObjects"] = {"title": [{"properties": {"show": lit("true"), "text": lit(f"'{title}'")}}]}
    wjson(f"{R}/pages/{page}/visuals/{name}/visual.json", {
        "$schema": f"{SCH}/item/report/definition/visualContainer/1.0.0/schema.json", "name": name,
        "position": {"x": x, "y": y, "z": vis_count[0] * 1000, "height": h, "width": w}, "visual": v})
def page(pid, display):
    pages.append(pid)
    wjson(f"{R}/pages/{pid}/page.json", {"$schema": f"{SCH}/item/report/definition/page/1.0.0/schema.json",
          "name": pid, "displayName": display, "displayOption": "FitToPage", "height": 720, "width": 1280})
def textbox(pid, text, x, y, w, h, size="20pt", color="#1F3864", bold=True):
    visual(pid, "textbox", x, y, w, h, objects={"general": [{"properties": {"paragraphs": [{"textRuns": [
        {"value": text, "textStyle": {"fontWeight": "bold" if bold else "normal", "fontSize": size, "color": color}}]}]}}]})
NO_CAT = {"categoryLabels": [{"properties": {"show": lit("false")}}]}
def card(pid, measure, x, y, w=236, h=110):
    visual(pid, "card", x, y, w, h, roles={"Values": [f"_Measures.{measure}"]}, title=measure, objects=NO_CAT)
def slicer(pid, ref, x, y, w, h, title, mode="Dropdown"):
    visual(pid, "slicer", x, y, w, h, roles={"Values": [ref]}, title=title, objects={
        "data": [{"properties": {"mode": lit(f"'{mode}'")}}], "header": [{"properties": {"show": lit("false")}}],
        "selection": [{"properties": {"singleSelect": lit("true" if mode == "Basic" else "false")}}]})

# ---- Page 1: Executive overview ----
page("p1_overview", "1. Executive Overview")
textbox("p1_overview", "Zenvy Retail: sales are growing, so why is profit falling?", 20, 10, 900, 50)
visual("p1_overview", "card", 20, 60, 900, 60, roles={"Values": ["_Measures.Dashboard Title"]},
       objects={**NO_CAT, "labels": [{"properties": {"fontSize": lit("16D"), "color": {"solid": {"color": lit("'#C00000'")}}}}]})
slicer("p1_overview", "Date.Year", 950, 20, 150, 80, "Year")
slicer("p1_overview", "Customers.region", 1110, 20, 150, 80, "Region")
for i, m in enumerate(["Net Sales", "Profit", "Profit Margin %", "Orders", "Return Rate %"]):
    card("p1_overview", m, 20 + i * 188, 170, 178, 100)
visual("p1_overview", "lineClusteredColumnComboChart", 20, 290, 820, 410,
       roles={"Category": ["Date.Year-Month"], "Y": ["_Measures.Net Sales"], "Y2": ["_Measures.Profit Margin %"]},
       title="Monthly revenue vs profit margin", sort=("Date.Year-Month", "Ascending"))
visual("p1_overview", "clusteredColumnChart", 860, 290, 400, 410,
       roles={"Category": ["Customers.region"], "Y": ["_Measures.Profit"], "Series": ["Date.Year"]},
       title="Profit by region: 2024 vs 2025")

# ---- Page 2: Profit diagnosis ----
page("p2_diagnosis", "2. Profit Diagnosis")
textbox("p2_diagnosis", "Why did profit fall? Deep discounts on Electronics & Furniture", 20, 10, 1240, 50)
visual("p2_diagnosis", "clusteredBarChart", 20, 70, 610, 300,
       roles={"Category": ["Products.category"], "Y": ["_Measures.Profit Change 2025 vs 2024"]},
       title="Profit change 2025 vs 2024 by category", sort=("_Measures.Profit Change 2025 vs 2024", "Ascending"))
visual("p2_diagnosis", "clusteredColumnChart", 650, 70, 610, 300,
       roles={"Category": ["Sales.discount_band"], "Y": ["_Measures.Profit Margin %", "_Measures.Return Rate %"]},
       title="Deeper discount = lower margin and more returns", sort=("Sales.discount_band", "Ascending"))
visual("p2_diagnosis", "pivotTable", 20, 390, 610, 310,
       roles={"Rows": ["Customers.region"], "Columns": ["Products.category"], "Values": ["_Measures.Deep Discount Revenue Share %"]},
       title="Revenue share sold at 25%+ discount")
visual("p2_diagnosis", "lineChart", 650, 390, 610, 310,
       roles={"Category": ["Date.Year-Month"], "Y": ["_Measures.Deep Discount Revenue Share %", "_Measures.Profit Margin %"]},
       title="Deep-discount share vs profit margin by month", sort=("Date.Year-Month", "Ascending"))

# ---- Page 3: Customers, returns & what-if ----
page("p3_action", "3. Customers, Returns & What-If")
textbox("p3_action", "Who did the sale bring in, and what if we cap discounts?", 20, 10, 1240, 50)
visual("p3_action", "clusteredBarChart", 20, 70, 410, 300,
       roles={"Category": ["Customers.acquisition_channel"], "Y": ["_Measures.Repeat Customer Rate %"]},
       title="Repeat-purchase rate by acquisition channel")
visual("p3_action", "clusteredColumnChart", 445, 70, 400, 300,
       roles={"Category": ["Customers.acquisition_channel"], "Y": ["_Measures.Profit per Customer"]},
       title="Lifetime profit per customer")
visual("p3_action", "donutChart", 860, 70, 400, 300,
       roles={"Category": ["Sales.return_reason"], "Y": ["_Measures.Returned Lines"]},
       title="Why products come back (filter by category)")
textbox("p3_action", "What-if: cap all 2025 discounts", 20, 390, 600, 40, size="14pt")
slicer("p3_action", "Discount Cap.Discount Cap", 20, 435, 190, 265, "Discount cap", mode="Basic")
slicer("p3_action", "Volume Loss.Volume Loss", 220, 435, 190, 265, "Volume lost", mode="Basic")
card("p3_action", "Profit 2025", 430, 450, 260, 110)
card("p3_action", "Scenario Profit 2025", 700, 450, 260, 110)
card("p3_action", "Scenario Profit Uplift", 970, 450, 290, 110)
textbox("p3_action", "Pick one discount cap and one volume-loss value. Default (none selected) = 15% cap, 30% volume loss. "
        "Capped orders are assumed to return at the normal 7% rate.", 430, 580, 830, 100, size="11pt", color="#595959", bold=False)

wjson(f"{R}/pages/pages.json", {"$schema": f"{SCH}/item/report/definition/pagesMetadata/1.0.0/schema.json",
      "pageOrder": pages, "activePageName": pages[0]})
print("PBIP written to", ROOT, "| data folder:", DATA)
