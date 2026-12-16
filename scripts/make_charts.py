"""Creates README charts from the verified SQL result files."""
import pandas as pd, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
plt.rcParams.update({"font.family":"Segoe UI","axes.spines.top":False,"axes.spines.right":False,"axes.titleweight":"bold","axes.titlesize":13})
NAVY, BLUE, ORANGE, RED, GREY = "#1F3864", "#2E75B6", "#ED7D31", "#C00000", "#A6A6A6"
R = "sql/results/"

m = pd.read_csv(R+"02_q2.csv")
fig, ax = plt.subplots(figsize=(11,4.2))
ax.bar(m.order_month, m.revenue/1e5, color=[BLUE if x.startswith("2025") else GREY for x in m.order_month])
ax.set_ylabel("Revenue (₹ lakh)"); ax.tick_params(axis="x", rotation=60, labelsize=8)
ax2 = ax.twinx(); ax2.plot(m.order_month, m.margin_pct, color=RED, marker="o", lw=2); ax2.set_ylabel("Profit margin %", color=RED)
ax2.spines["top"].set_visible(False); ax2.axhline(0, color=RED, lw=0.6, ls=":")
ax.set_title("Revenue kept rising in 2025, but margin collapsed in Mega Sale months (Jun–Jul, Oct–Nov)")
fig.tight_layout(); fig.savefig("images/01_monthly_trend.png", dpi=150)

d = pd.read_csv(R+"03_q2.csv")
fig, ax = plt.subplots(figsize=(7,4))
cols = [NAVY, BLUE, ORANGE, RED]
b = ax.bar(d.discount_band, d.margin_pct, color=cols)
for rect, mp, rr in zip(b, d.margin_pct, d.return_rate_pct):
    ax.annotate(f"{mp:.1f}% margin\n{rr:.1f}% returns", (rect.get_x()+rect.get_width()/2, mp), ha="center",
                va="bottom" if mp>0 else "top", fontsize=9, xytext=(0, 4 if mp>0 else -4), textcoords="offset points")
ax.axhline(0, color="black", lw=0.8); ax.set_ylabel("Profit margin %"); ax.set_xlabel("Discount band"); ax.set_ylim(-26, 28)
ax.set_title("Orders discounted 25%+ lose money and get returned twice as often")
fig.tight_layout(); fig.savefig("images/02_discount_bands.png", dpi=150)

c = pd.read_csv(R+"03_q1.csv").sort_values("profit_change")
fig, ax = plt.subplots(figsize=(7,3.8))
ax.barh(c.category, c.profit_change/1e5, color=[RED if v<-1e6 else GREY for v in c.profit_change])
for y, (v, s) in enumerate(zip(c.profit_change/1e5, c.share_of_total_change_pct)):
    ax.text(v-0.5 if v<0 else v+0.5, y, f"₹{v:.1f} L  ({s:.0f}%)", va="center", ha="right" if v<0 else "left", fontsize=9)
ax.set_xlabel("Profit change 2025 vs 2024 (₹ lakh)"); ax.set_xlim(-40, 6); ax.axvline(0, color="black", lw=0.8)
ax.set_title("Electronics accounts for ~80% of the profit decline")
fig.tight_layout(); fig.savefig("images/03_category_profit_change.png", dpi=150)

a = pd.read_csv(R+"03_q6.csv").sort_values("repeat_rate_pct")
fig, ax = plt.subplots(figsize=(7,3.4))
ax.barh(a.acquisition_channel, a.repeat_rate_pct, color=[RED if x=="Mega Sale Promo" else BLUE for x in a.acquisition_channel])
for y, (v, p) in enumerate(zip(a.repeat_rate_pct, a.avg_lifetime_profit)):
    ax.text(v+1, y, f"{v:.0f}% repeat | ₹{p:,.0f} profit/customer", va="center", fontsize=9)
ax.set_xlim(0, 125); ax.set_xlabel("Customers who ordered again (%)")
ax.set_title("Customers acquired by the Mega Sale almost never come back")
fig.tight_layout(); fig.savefig("images/04_customer_repeat_rate.png", dpi=150)
print("charts ok")
