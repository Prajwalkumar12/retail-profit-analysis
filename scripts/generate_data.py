"""
Generates a synthetic (fictional) e-commerce dataset for 'Zenvy Retail'.
FY2024 -> FY2025: revenue grows, but profit falls. The causes are planted
in the data so the analysis can uncover them:
  1. 'Mega Sale' deep discounts (30-50%) in Electronics & Furniture during 2025
  2. Returns are much higher on deeply discounted orders and in Fashion
  3. Customers acquired through deep discounts rarely buy again
Run:  python scripts/generate_data.py
"""
import numpy as np, pandas as pd, random
from datetime import date, timedelta

rng = np.random.default_rng(42); random.seed(42)
OUT_RAW, OUT_CLEAN = "data/raw/", "data/clean/"

# ---------------- Products ----------------
catalog = {
 "Electronics":   {"Mobiles":(8000,30000),"Laptops":(35000,80000),"Headphones":(1000,6000),"Smartwatches":(2500,15000)},
 "Furniture":     {"Chairs":(3000,12000),"Tables":(5000,20000),"Sofas":(18000,55000),"Bookshelves":(3500,9000)},
 "Fashion":       {"Men's Wear":(600,3000),"Women's Wear":(700,3500),"Footwear":(900,5000),"Accessories":(300,2000)},
 "Home & Kitchen":{"Cookware":(800,4500),"Appliances":(2000,12000),"Decor":(400,2500),"Storage":(300,1800)},
 "Beauty":        {"Skincare":(250,1800),"Haircare":(200,1200),"Fragrances":(800,4000),"Makeup":(300,2000)},
}
margin = {"Electronics":0.22,"Furniture":0.30,"Fashion":0.45,"Home & Kitchen":0.35,"Beauty":0.50}
brands = ["Aurex","Kivo","Nimbus","Orvia","Pexa","Quilo","Rumi","Sava","Tezla","Vanto"]
SINGULAR = {'Mobiles':'Mobile','Laptops':'Laptop','Headphones':'Headphones','Smartwatches':'Smartwatch','Chairs':'Chair','Tables':'Table','Sofas':'Sofa','Bookshelves':'Bookshelf','Accessories':'Accessory','Appliances':'Appliance','Fragrances':'Fragrance'}
prows, pid = [], 1
for cat, subs in catalog.items():
    for sub,(lo,hi) in subs.items():
        for _ in range(4):
            price = round(float(rng.uniform(lo,hi)), -1) - 1
            cost  = round(price*(1-margin[cat])*float(rng.uniform(0.95,1.05)),2)
            prows.append(dict(product_id=f"P{pid:04d}", product_name=f"{random.choice(brands)} {SINGULAR.get(sub, sub)} {random.choice(['Lite','Pro','Max','Plus','Classic','Neo'])}",
                              category=cat, sub_category=sub, list_price=price, unit_cost=cost))
            pid += 1
products = pd.DataFrame(prows)

# ---------------- Customers ----------------
geo = {"North":[("Delhi","Delhi"),("Gurugram","Haryana"),("Jaipur","Rajasthan"),("Lucknow","Uttar Pradesh"),("Chandigarh","Punjab")],
       "South":[("Bengaluru","Karnataka"),("Chennai","Tamil Nadu"),("Hyderabad","Telangana"),("Kochi","Kerala"),("Mysuru","Karnataka")],
       "East": [("Kolkata","West Bengal"),("Bhubaneswar","Odisha"),("Patna","Bihar"),("Guwahati","Assam"),("Ranchi","Jharkhand")],
       "West": [("Mumbai","Maharashtra"),("Pune","Maharashtra"),("Ahmedabad","Gujarat"),("Surat","Gujarat"),("Indore","Madhya Pradesh")]}
first = ["Aarav","Vivaan","Aditya","Ishaan","Rohan","Kabir","Arjun","Sai","Ananya","Diya","Isha","Meera","Priya","Riya","Sneha","Kavya","Neha","Pooja","Rahul","Vikram","Nikhil","Tanvi","Aisha","Zoya","Farhan","Imran","Simran","Harpreet","Gaurav","Swati"]
last  = ["Sharma","Verma","Gupta","Iyer","Reddy","Nair","Das","Banerjee","Patel","Shah","Mehta","Singh","Khan","Joshi","Kulkarni","Rao","Pillai","Bose","Agarwal","Chopra"]
region_w = {"North":0.28,"South":0.30,"East":0.17,"West":0.25}
crows=[]
def new_customer(cid, signup, acq):
    reg = rng.choice(list(region_w), p=list(region_w.values()))
    city, state = geo[reg][rng.integers(5)]
    return dict(customer_id=f"C{cid:05d}", customer_name=f"{random.choice(first)} {random.choice(last)}",
                city=city, state=state, region=reg,
                segment=rng.choice(["Consumer","Corporate","Small Business"],p=[0.65,0.2,0.15]),
                signup_date=signup, acquisition_channel=acq)

# ---------------- Orders ----------------
start, end = date(2024,1,1), date(2025,12,31)
days = (end-start).days+1
orders, items, returns = [], [], []
customers = {}
cid_next, oid = 1, 100001
existing = []        # (cid, loyalty_prob)
ship_modes = ["Standard","Express","Same Day"]; ship_p=[0.7,0.22,0.08]
ship_cost_rate = {"Standard":0.03,"Express":0.06,"Same Day":0.10}
channels = ["Website","Mobile App","Marketplace"]

def is_mega_sale(d):  # 2025 campaign: Mar, Jun-Jul, Oct-Nov
    return d.year==2025 and d.month in (6,7,10,11)

for i in range(days):
    d = start + timedelta(days=i)
    season = 1.0 + 0.35*(d.month in (10,11)) + 0.15*(d.month==12) - 0.1*(d.month in (2,6))
    base = 9.0 if d.year==2024 else 10.0
    if is_mega_sale(d): base *= 1.45
    n = rng.poisson(base*season)
    for _ in range(n):
        mega = is_mega_sale(d)
        # new vs returning customer
        p_new = 0.55 if not existing else (0.62 if mega else 0.38)
        if rng.random() < p_new or not existing:
            acq = "Mega Sale Promo" if mega else rng.choice(["Organic","Paid Ads","Referral"],p=[0.5,0.3,0.2])
            c = new_customer(cid_next, d, acq); customers[c["customer_id"]] = c
            loyal = 0.10 if acq=="Mega Sale Promo" else 0.9
            existing.append((c["customer_id"], loyal)); cid_next += 1; cust = c
        else:
            # pick returning customer weighted by loyalty
            while True:
                cc, lp = existing[rng.integers(len(existing))]
                if rng.random() < lp: break
            cust = customers[cc]
        sm = rng.choice(ship_modes,p=ship_p)
        orders.append(dict(order_id=f"ORD{oid}", order_date=d, customer_id=cust["customer_id"],
                           ship_mode=sm, sales_channel=rng.choice(channels,p=[0.4,0.45,0.15])))
        # items
        k = rng.choice([1,2,3,4],p=[0.55,0.28,0.12,0.05])
        cat_p = [0.24,0.12,0.26,0.22,0.16]
        if mega: cat_p = [0.36,0.20,0.18,0.16,0.10]
        cats = list(catalog)
        for j in range(k):
            cat = rng.choice(cats,p=cat_p)
            pr = products[products.category==cat].sample(1, random_state=int(rng.integers(1e9))).iloc[0]
            qty = int(rng.choice([1,1,1,2,2,3])) if cat in ("Fashion","Beauty","Home & Kitchen") else int(rng.choice([1,1,1,1,2]))
            disc = float(rng.choice([0,0.05,0.10,0.15],p=[0.4,0.3,0.2,0.1]))
            if mega and cat in ("Electronics","Furniture") and (cust["region"] in ("North","West") or rng.random()<0.35):
                disc = float(rng.choice([0.25,0.30,0.35,0.40]))
            elif mega:
                disc = float(rng.choice([0.10,0.15,0.20]))
            elif d.year==2025 and cat=="Fashion":
                disc = float(rng.choice([0.05,0.10,0.15,0.20,0.25]))
            gross = round(pr.list_price*qty,2)
            ship = round(gross*(1-disc)*ship_cost_rate[sm],2)
            items.append(dict(order_id=f"ORD{oid}", line_no=j+1, product_id=pr.product_id, quantity=qty,
                              unit_price=pr.list_price, discount_pct=disc, shipping_cost=ship))
            # returns
            p_ret = 0.04 + (0.09 if cat=="Fashion" else 0) + (0.10 if disc>=0.30 else 0) + (0.02 if sm=="Same Day" else 0)
            if rng.random() < p_ret:
                returns.append(dict(order_id=f"ORD{oid}", line_no=j+1,
                                    return_date=d+timedelta(days=int(rng.integers(3,25))),
                                    return_reason=rng.choice(["Damaged","Wrong Size","Not as Described","Quality Issue","Changed Mind","Late Delivery"],
                                                             p=([0.1,0.35,0.2,0.15,0.15,0.05] if cat=="Fashion" else [0.25,0.02,0.2,0.28,0.2,0.05]))))
        oid += 1

orders = pd.DataFrame(orders); items = pd.DataFrame(items); returns = pd.DataFrame(returns)
cust = pd.DataFrame(customers.values())

# ---------------- Save CLEAN ----------------
products.to_csv(OUT_CLEAN+"products.csv", index=False)
cust.to_csv(OUT_CLEAN+"customers.csv", index=False)
orders.to_csv(OUT_CLEAN+"orders.csv", index=False)
items.to_csv(OUT_CLEAN+"order_items.csv", index=False)
returns.to_csv(OUT_CLEAN+"returns.csv", index=False)

# ---------------- Save RAW (dirty copies for the cleaning exercise) ----------------
rc = cust.copy()
idx = rc.sample(frac=0.08, random_state=1).index; rc.loc[idx,"city"] = rc.loc[idx,"city"].str.upper()
idx = rc.sample(frac=0.06, random_state=2).index; rc.loc[idx,"city"] = "  " + rc.loc[idx,"city"] + " "
idx = rc.sample(frac=0.05, random_state=3).index; rc.loc[idx,"customer_name"] = rc.loc[idx,"customer_name"].str.lower()
idx = rc.sample(frac=0.03, random_state=4).index; rc.loc[idx,"segment"] = None
rc["signup_date"] = pd.to_datetime(rc.signup_date)
idx = rc.sample(frac=0.10, random_state=5).index
rc["signup_date"] = rc.signup_date.dt.strftime("%Y-%m-%d"); rc.loc[idx,"signup_date"] = pd.to_datetime(rc.loc[idx,"signup_date"]).dt.strftime("%d/%m/%Y")
rc = pd.concat([rc, rc.sample(n=120, random_state=6)]).sample(frac=1, random_state=7)
rc.to_csv(OUT_RAW+"customers_raw.csv", index=False)
ro = pd.concat([orders, orders.sample(n=85, random_state=8)]).sample(frac=1, random_state=9).reset_index(drop=True)
ix = ro.sample(frac=0.02, random_state=10).index; ro.loc[ix,"ship_mode"] = ro.loc[ix,"ship_mode"].str.lower()
ro.to_csv(OUT_RAW+"orders_raw.csv", index=False)
items.to_csv(OUT_RAW+"order_items_raw.csv", index=False)
products.to_csv(OUT_RAW+"products_raw.csv", index=False)
returns.to_csv(OUT_RAW+"returns_raw.csv", index=False)
print(len(products), len(cust), len(orders), len(items), len(returns))
