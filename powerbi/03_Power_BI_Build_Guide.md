# Power BI Build Guide — Zenvy Retail Profit Diagnosis

This guide walks you through building the 3-page report in about 2–3 hours. Every number it shows can be checked against the SQL results in `sql/results/` and the Excel workbook.

## 1. Load and clean data (Power Query)
1. **Home ▸ Transform data**. Create a text parameter called `FolderPath` that points to your `data/raw/` folder (end the path with `\`).
2. Create five blank queries: **Customers, Orders, Products, Returns, Sales**. Paste the matching block from `01_Power_Query_Cleaning.m` into each one.
3. Right-click **Orders** and **Returns** and untick *Enable load*. They are only used to build Sales.
4. Check the result: Customers should have **3,488** rows and Sales **13,103** rows.

## 2. Data model (star schema)
```
             Products (1) ──┐
                            ▼ *
 Date (1) ──────────▶ *  Sales  * ◀────────── (1) Customers
   Date[Date] → Sales[order_date]
```
- All relationships are single-direction, one-to-many.
- Mark `Date` as the date table (**Table tools ▸ Mark as date table**).
- Sort `Date[Month]` by `Date[Month No]`.
- Hide the key columns (product_id, customer_id) in the report view.

## 3. Measures
Create an empty `_Measures` table and paste in the measures from `02_DAX_Measures.dax`. Then add two **What-if parameters**: Discount Cap (0.05–0.40, default 0.15) and Volume Loss (0–0.60, default 0.30).

Check your measures against these values (both years, no filters):
| Measure | 2024 | 2025 |
|---|---|---|
| Net Sales | ₹5,42,37,231 | ₹7,44,30,144 |
| Profit | ₹1,00,00,855 | ₹53,92,207 |
| Profit Margin % | 18.4% | 7.2% |
| Orders | 3,446 | 4,442 |

## 4. Report pages
Import the theme first: **View ▸ Themes ▸ Browse ▸ `zenvy_theme.json`**.

### Page 1 — Executive Overview ("What happened?")
| Visual | Fields |
|---|---|
| Title card | `[Dashboard Title]` (dynamic text) |
| 5 KPI cards | Net Sales, Profit, Profit Margin %, Orders, Return Rate %. Each card shows its YoY % as a reference label |
| Line + clustered column chart | X: `Date[Year-Month]`; Columns: Net Sales; Line: Profit Margin % |
| Slicers | Year, Region (tile style), Category (dropdown) |
| Filled map or bar | Profit by `Customers[region]` |

### Page 2 — Profit Diagnosis ("Why did it happen?")
| Visual | Fields |
|---|---|
| Waterfall | Category: `Products[category]`; Y: `Profit Change vs PY` (filter Year = 2025). This shows Electronics driving ~80% of the drop |
| Clustered column | X: `discount_band`; Y: Profit Margin % and Return Rate %. Conditional colour uses `[Margin Color]` |
| Matrix | Rows: region; Columns: category; Values: Deep Discount Revenue Share %. Add background colour scales |
| Scatter | Each dot = product; X: Avg Discount %; Y: Profit Margin %; Size: Net Sales |
| Decomposition tree | Analyze: Profit; Explain by: Year ▸ Category ▸ Region ▸ discount_band |

### Page 3 — Customers, Returns & What-If ("What should we do?")
| Visual | Fields |
|---|---|
| Clustered bar | acquisition_channel × Repeat Customer Rate % |
| Card | Profit per Customer (with acquisition_channel slicer) |
| Donut | Return reasons (`Returns[return_reason]`). Add a Category slicer to show Fashion's "Wrong Size" problem |
| What-if slicers | Discount Cap, Volume Loss |
| KPI cards | Profit (2025), Scenario Profit, Scenario Profit Uplift |

## 5. Finishing touches (these impress interviewers)
- **Drill-through**: from any category on Page 2 to a "Product Detail" page.
- **Tooltip page**: hover over a month to see its top 3 categories and its discount share.
- **Bookmarks**: a "2024 vs 2025" toggle button.
- **Field parameter**: let the user switch the chart metric between Net Sales, Profit and Margin.
- Add **alt text** to every visual and keep the colours consistent with the theme.
- Publish to Power BI Service (free account) and put the public link (*Publish to web*) in your README.
- Export page screenshots to `images/` and embed them in the README.
