// =====================================================================
// Power Query (M) — paste each block into Home ▸ Transform data ▸ New Source ▸ Blank Query ▸ Advanced Editor
// Change FolderPath to where you saved the repo's data/raw folder.
// =====================================================================

// ---------- Parameter: FolderPath (create as Manage Parameters ▸ New, type Text) ----------
// "C:\Projects\zenvy-retail-analysis\data\raw\"

// ---------- Query: Customers ----------
let
    Source      = Csv.Document(File.Contents(FolderPath & "customers_raw.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Promoted    = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Trimmed     = Table.TransformColumns(Promoted, {{"city", each Text.Proper(Text.Trim(_)), type text},
                                                   {"customer_name", each Text.Proper(Text.Trim(_)), type text}}),
    FixSegment  = Table.ReplaceValue(Trimmed, "", "Unknown", Replacer.ReplaceValue, {"segment"}),
    // signup_date arrives as both 2024-03-05 and 05/03/2024
    FixDate     = Table.TransformColumns(FixSegment, {{"signup_date", each
                     if Text.Contains(_, "/") then Date.FromText(_, [Format="dd/MM/yyyy"]) else Date.FromText(_, [Format="yyyy-MM-dd"]), type date}}),
    Deduped     = Table.Distinct(FixDate, {"customer_id"}),
    Typed       = Table.TransformColumnTypes(Deduped, {{"customer_id", type text}, {"state", type text},
                     {"region", type text}, {"segment", type text}, {"acquisition_channel", type text}})
in
    Typed

// ---------- Query: Orders ----------
let
    Source      = Csv.Document(File.Contents(FolderPath & "orders_raw.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Promoted    = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed       = Table.TransformColumnTypes(Promoted, {{"order_date", type date}}),
    FixShipMode = Table.TransformColumns(Typed, {{"ship_mode", Text.Proper, type text}}),   // "same day" -> "Same Day"
    Deduped     = Table.Distinct(FixShipMode)
in
    Deduped

// ---------- Query: Products ----------
let
    Source   = Csv.Document(File.Contents(FolderPath & "products_raw.csv"), [Delimiter=",", Encoding=65001]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed    = Table.TransformColumnTypes(Promoted, {{"list_price", Currency.Type}, {"unit_cost", Currency.Type}})
in
    Typed

// ---------- Query: Returns ----------
let
    Source   = Csv.Document(File.Contents(FolderPath & "returns_raw.csv"), [Delimiter=",", Encoding=65001]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed    = Table.TransformColumnTypes(Promoted, {{"line_no", Int64.Type}, {"return_date", type date}}),
    LineKey  = Table.AddColumn(Typed, "line_key", each [order_id] & "-" & Text.From([line_no]), type text)
in
    LineKey

// ---------- Query: Sales (fact) ----------
// Merges Orders onto Order Items and flags returns, so all measures can run off one fact table.
let
    Source    = Csv.Document(File.Contents(FolderPath & "order_items_raw.csv"), [Delimiter=",", Encoding=65001]),
    Promoted  = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed     = Table.TransformColumnTypes(Promoted, {{"line_no", Int64.Type}, {"quantity", Int64.Type},
                   {"unit_price", Currency.Type}, {"discount_pct", type number}, {"shipping_cost", Currency.Type}}),
    LineKey   = Table.AddColumn(Typed, "line_key", each [order_id] & "-" & Text.From([line_no]), type text),
    MergeOrd  = Table.NestedJoin(LineKey, {"order_id"}, Orders, {"order_id"}, "o", JoinKind.Inner),
    ExpandOrd = Table.ExpandTableColumn(MergeOrd, "o", {"order_date","customer_id","ship_mode","sales_channel"}),
    MergeRet  = Table.NestedJoin(ExpandOrd, {"line_key"}, Returns, {"line_key"}, "r", JoinKind.LeftOuter),
    IsReturned= Table.AddColumn(MergeRet, "is_returned", each if Table.IsEmpty([r]) then 0 else 1, Int64.Type),
    DropR     = Table.RemoveColumns(IsReturned, {"r"}),
    Band      = Table.AddColumn(DropR, "discount_band", each
                   if [discount_pct] = 0 then "0%" else if [discount_pct] <= 0.15 then "1-15%"
                   else if [discount_pct] < 0.25 then "16-24%" else "25%+", type text)
in
    Band
