"""
Dummy data generator for the Marketing Insights dashboard.

Builds two years (2022-2023) of daily, ad-set-level marketing data.
2022 exists so every "vs previous period" number on the dashboard is real.

How it works, top down:
  1. Monthly spend per channel is set by hand (this is the story).
  2. Each channel's spend is split across its data sources, by quarter.
  3. Each source's spend is split across the campaigns live that day, then ad sets.
  4. Volume comes from unit economics, never from independent random numbers:
        impressions = spend / CPM * 1000
        clicks      = impressions * CTR
        conversions = clicks * conversion rate
     so CPM, CPC and CTR always agree with each other.
  5. Diminishing returns: when a paid channel spends far above its normal level,
     cost per click goes up and conversion rate goes down.

Run:  python generate_data.py            -> out/marketing_data.csv
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 2023
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "out")
rng = np.random.default_rng(SEED)

# 1. Monthly spend by channel, in $M ---------------------------------------
Q1 = 0.922  # brings Q1 2023 to about $36M
SPEND = {
    "Programmatic": [4.1, 3.9, 5.2, 4.6, 5.9, 4.8, 6.1, 8.4, 6.0, 5.65, 6.15, 5.75]
    + [6.2 * Q1, 4.65 * Q1, 7.65 * Q1, 4.8, 9.4, 5.35, 7.45, 12.5, 8.1, 5.35, 6.5, 7.05],
    "Paid Search": [2.2, 2.6, 3.3, 2.9, 2.7, 2.8, 3.4, 3.9, 3.0, 4.0, 4.8, 4.35]
    + [2.55 * Q1, 5.35 * Q1, 8.5 * Q1, 3.45, 2.95, 3.1, 4.4, 4.55, 2.95, 7.95, 4.05, 7.05],
    "Paid Social": [1.0, 0.9, 1.5, 2.1, 2.0, 2.3, 2.9, 3.2, 1.4, 1.55, 2.2, 1.55]
    + [1.25 * Q1, 0.8 * Q1, 2.1 * Q1, 4.35, 2.9, 3.7, 4.95, 5.1, 0.7, 3.8, 1.55, 2.25],
}

# 2. Data sources -----------------------------------------------------------
# share: slice of the channel's spend, one value per quarter 2022Q1..2023Q4
# cpm in $, ctr and cvr as fractions. ctr_q lets CTR drift by quarter.
FLAT = [1] * 8
SOURCES = {
    "Amazon Ad Server (Sizmek)": dict(channel="Programmatic", cpm=5.2, ctr=.0031, cvr=.0070,
        share=[.05, .06, .07, .08, .18, .20, .21, .21], ctr_q=[1, 1, 1, 1, .90, .91, .87, .90]),
    "StackAdapt": dict(channel="Programmatic", cpm=6.4, ctr=.0036, cvr=.0062,
        share=[.13, .14, .15, .15, .19, .20, .20, .20], ctr_q=[1, 1, 1, 1, .93, .94, .90, .93]),
    "Google Display & Video 360": dict(channel="Programmatic", cpm=7.2, ctr=.0026, cvr=.0054,
        share=[.22, .22, .23, .24, .27, .27, .28, .28], ctr_q=[1, 1, 1, 1, .94, .95, .92, .95]),
    "The Trade Desk": dict(channel="Programmatic", cpm=9.6, ctr=.0015, cvr=.0040,
        share=[.60, .58, .55, .53, .36, .33, .31, .31], ctr_q=FLAT),
    "Google Ads": dict(channel="Paid Search", cpc=2.55, ctr=.052, cvr=.047,
        share=[.40, .41, .42, .43, .62, .63, .64, .64], ctr_q=[1, 1, 1, 1, 1.02, 1.03, 1.03, 1.04]),
    "Bing Ads (Microsoft Advertising)": dict(channel="Paid Search", cpc=1.85, ctr=.036, cvr=.043,
        share=[.15, .15, .15, .15, .13, .13, .13, .13], ctr_q=[1, 1, 1, 1, .982, .98, .98, .98]),
    "Google Search Ads 360": dict(channel="Paid Search", cpc=3.10, ctr=.046, cvr=.051,
        share=[.45, .44, .43, .42, .25, .24, .23, .23], ctr_q=[1, 1, 1, 1, .97, .98, .98, .98]),
    "Facebook": dict(channel="Paid Social", cpm=9.6, ctr=.0112, cvr=.0175,
        share=[.55, .54, .52, .50, .53, .54, .52, .54], ctr_q=[1, 1, .98, .97, .99, 1.0, 1.0, 1.0]),
    "TikTok Ads": dict(channel="Paid Social", cpm=6.3, ctr=.0088, cvr=.0095,
        share=[.45, .46, .48, .50, .29, .30, .34, .30], ctr_q=FLAT),
    "LinkedIn Ads": dict(channel="Paid Social", cpm=33.0, ctr=.0056, cvr=.0120,
        share=[0, 0, 0, 0, .18, .16, .14, .16], ctr_q=FLAT),
    # Organic has no spend, so it is driven by monthly impressions (M) instead.
    "Google Search Console": dict(channel="Organic", ctr=.029, cvr=.029, ctr_q=FLAT,
        impr=[40, 41, 43, 43, 44, 45, 48, 51, 47, 50, 55, 53, 49, 47, 50, 51, 53, 54, 58, 62, 57, 59, 66, 64]),
    "Instagram Organic": dict(channel="Organic", ctr=.0072, cvr=.011, ctr_q=FLAT,
        impr=[9, 9, 10, 10, 11, 11, 12, 13, 11, 12, 14, 13, 12, 11.5, 13, 13, 14, 14, 15, 17, 15, 15, 18, 17]),
}

# 3. Campaigns --------------------------------------------------------------
# (name, first day, last day, weight, cpm x, ctr x, cvr x, video view rate, ad sets)
ALWAYS = ("2022-01-01", "2023-12-31")
def c(name, start, end, w, cpm, ctr, cvr, vvr, *adsets):
    return dict(name=name, start=start, end=end, w=w, cpm=cpm, ctr=ctr, cvr=cvr, vvr=vvr, adsets=adsets)

CAMPAIGNS = {
    "Amazon Ad Server (Sizmek)": [
        c("AMZ Retargeting Always-On", *ALWAYS, 1.0, 1.15, 1.45, 1.8, 0, "Cart Abandoners", "Product Viewers 30d"),
        c("AMZ New Year Clearance Display", "2023-01-02", "2023-02-12", 1.2, .95, 1.0, 1.0, 0, "In-Market Electronics", "Lookalike 1%"),
        c("AMZ Spring Launch Prospecting", "2023-02-20", "2023-06-18", 1.3, .92, .85, .7, .22, "Lookalike 3%", "Contextual Tech"),
        c("AMZ Back-to-School 2022", "2022-07-11", "2022-09-18", 1.4, 1.0, .95, .9, .2, "Students 18-24", "Parents 35-54"),
        c("AMZ Back-to-School 2023", "2023-07-10", "2023-09-17", 1.6, 1.0, .9, .9, .2, "Students 18-24", "Parents 35-54"),
        c("AMZ Holiday Gifting 2022", "2022-11-01", "2022-12-31", 1.2, 1.15, 1.05, 1.2, .15, "Gift Shoppers", "Lookalike 1%"),
        c("AMZ Holiday Gifting 2023", "2023-10-30", "2023-12-31", 1.3, 1.15, 1.05, 1.2, .15, "Gift Shoppers", "Lookalike 1%"),
    ],
    "StackAdapt": [
        c("SA Native Prospecting Always-On", *ALWAYS, 1.0, .95, 1.1, .8, 0, "Contextual Tech", "In-Market Electronics"),
        c("SA Winter Audio Launch", "2023-01-09", "2023-03-26", .9, 1.05, 1.0, .9, .35, "Audio Enthusiasts", "Lookalike 1%"),
        c("SA Smart Home Consideration", "2023-04-03", "2023-10-01", .9, 1.0, .95, 1.0, .25, "New Homeowners", "Contextual Home"),
        c("SA Retargeting 2022", "2022-01-01", "2022-12-31", .7, 1.1, 1.3, 1.6, 0, "Product Viewers 30d", "Cart Abandoners"),
        c("SA Retargeting 2023", "2023-01-01", "2023-12-31", .7, 1.1, 1.3, 1.6, 0, "Product Viewers 30d", "Cart Abandoners"),
    ],
    "Google Display & Video 360": [
        c("DV360 Online Video Always-On", *ALWAYS, 1.0, 1.2, .75, .8, .52, "In-Market Electronics", "Affinity Tech"),
        c("DV360 Display Prospecting", *ALWAYS, .8, .8, 1.2, .9, 0, "Lookalike 3%", "Contextual Tech"),
        c("DV360 Spring Launch Video", "2023-02-27", "2023-05-31", 1.4, 1.1, .8, .8, .55, "Affinity Tech", "Lookalike 3%"),
        c("DV360 Back-to-School Video 2023", "2023-07-10", "2023-09-17", 1.9, 1.1, .8, .8, .55, "Students 18-24", "Parents 35-54"),
        c("DV360 Holiday Video 2022", "2022-11-07", "2022-12-28", 1.2, 1.2, .8, 1.1, .5, "Gift Shoppers", "Affinity Tech"),
        c("DV360 Holiday Video 2023", "2023-11-06", "2023-12-28", 1.3, 1.2, .8, 1.1, .5, "Gift Shoppers", "Affinity Tech"),
    ],
    "The Trade Desk": [
        c("TTD Connected TV Brand", *ALWAYS, 1.0, 1.45, .55, .8, .82, "CTV Households", "Cord Cutters 25-44"),
        c("TTD Display Prospecting", *ALWAYS, .9, .65, 1.4, 1.0, 0, "Lookalike 3%", "In-Market Electronics"),
        c("TTD Holiday CTV 2022", "2022-11-01", "2022-12-31", .9, 1.4, .6, 1.1, .82, "CTV Households", "Gift Shoppers"),
        c("TTD Back-to-School CTV 2023", "2023-07-17", "2023-09-10", 1.2, 1.4, .6, .9, .82, "CTV Households", "Parents 35-54"),
    ],
    "Google Ads": [
        c("GADS Brand Search", *ALWAYS, .35, .55, 2.6, 1.9, 0, "Brand Exact", "Brand + Product"),
        c("GADS Non-Brand Audio", *ALWAYS, .8, 1.15, .85, .8, 0, "Headphones Phrase", "Speakers Phrase"),
        c("GADS Shopping Best Sellers", *ALWAYS, 1.0, .75, .7, 1.05, 0, "Top 50 SKUs", "High Margin SKUs"),
        c("GADS Q1 Growth Push", "2023-02-01", "2023-03-31", 1.7, 1.25, .8, .72, 0, "Generic Broad", "Competitor Terms"),
        c("GADS Prime Week Conquest", "2023-10-02", "2023-10-29", 1.4, 1.2, .85, .85, 0, "Competitor Terms", "Generic Broad"),
        c("GADS Holiday Shopping 2022", "2022-11-01", "2022-12-31", .9, 1.0, .85, 1.15, 0, "Gift Terms", "Top 50 SKUs"),
        c("GADS Holiday Shopping 2023", "2023-11-01", "2023-12-31", 1.1, 1.0, .85, 1.15, 0, "Gift Terms", "Top 50 SKUs"),
    ],
    "Bing Ads (Microsoft Advertising)": [
        c("MSA Brand Search", *ALWAYS, .4, .6, 2.1, 1.7, 0, "Brand Exact", "Brand + Product"),
        c("MSA Non-Brand Core", *ALWAYS, 1.0, 1.1, .85, .85, 0, "Headphones Phrase", "Laptops Phrase"),
    ],
    "Google Search Ads 360": [
        c("SA360 Brand Portfolio", *ALWAYS, .5, .6, 1.9, 1.7, 0, "Brand Exact", "Brand Phrase"),
        c("SA360 Category Portfolio", *ALWAYS, 1.0, 1.1, .85, .85, 0, "Laptops Phrase", "Smart Home Phrase"),
        c("SA360 Generic Broad 2022", "2022-01-01", "2022-12-31", .8, 1.1, .75, .7, 0, "Generic Broad", "Competitor Terms"),
    ],
    "Facebook": [
        c("FB Advantage+ Shopping", *ALWAYS, 1.0, 1.05, 1.15, 1.3, .12, "Broad 18-65", "Lookalike 1%"),
        c("FB Creator Video Refresh", "2023-01-16", "2023-12-31", 1.0, .92, 1.15, .95, .38, "Broad 18-34", "Audio Enthusiasts"),
        c("FB Static Catalog 2022", "2022-01-01", "2022-12-31", 1.0, 1.0, .9, .9, 0, "Broad 18-65", "Product Viewers 30d"),
        c("FB Summer Outdoor Audio", "2023-04-01", "2023-08-31", 1.3, 1.0, .95, .95, .3, "Lookalike 1%", "Broad 18-34"),
    ],
    "TikTok Ads": [
        c("TT Spark Ads Always-On", *ALWAYS, 1.0, 1.0, 1.0, 1.0, .46, "Gen Z 18-24", "Millennials 25-34"),
        c("TT Holiday Haul 2022", "2022-10-17", "2022-12-24", 1.4, 1.05, .95, 1.1, .46, "Gen Z 18-24", "Gift Shoppers"),
        c("TT Back-to-School 2023", "2023-07-10", "2023-08-31", 1.6, 1.0, .95, .95, .46, "Gen Z 18-24", "Students 18-24"),
    ],
    "LinkedIn Ads": [
        c("LI Business Accounts Launch", "2023-01-09", "2023-12-31", 1.0, 1.0, 1.0, 1.0, .08, "IT Decision Makers", "Procurement 200+"),
        c("LI Office Refresh Lead Gen", "2023-03-06", "2023-12-31", .7, 1.1, 1.1, 1.4, 0, "Facilities Managers", "Procurement 200+"),
    ],
    "Google Search Console": [
        c("SEO Category Pages", *ALWAYS, 1.0, 1, .9, 1.1, 0, "Headphones", "Laptops"),
        c("SEO Buying Guides", *ALWAYS, .8, 1, .8, .6, 0, "How-to Content", "Comparisons"),
        c("SEO Brand Queries", *ALWAYS, .3, 1, 2.2, 1.9, 0, "Brand Exact", "Store Locator"),
    ],
    "Instagram Organic": [
        c("IG Always-On Content", *ALWAYS, 1.0, 1, 1.0, 1.0, .35, "Reels", "Feed Posts"),
    ],
}

# Holiday auctions cost more; January is cheap.
SEASON_CPM = np.array([.96, .97, .99, 1.0, 1.01, 1.0, 1.0, 1.02, 1.01, 1.03, 1.09, 1.08])
# Monday..Sunday rhythm of each channel
WEEKDAY = {
    "Programmatic": [1.0, 1.02, 1.03, 1.03, 1.0, .96, .96],
    "Paid Search": [1.12, 1.10, 1.07, 1.04, .98, .82, .87],
    "Paid Social": [.95, .95, .97, 1.0, 1.04, 1.06, 1.03],
    "Organic": [1.10, 1.09, 1.07, 1.03, .96, .85, .90],
}
# 5. Strength of diminishing returns: (cost, conversion rate, CTR)
SATURATION = {"Programmatic": (.06, -.10, -.12), "Paid Search": (.20, -.12, -.03), "Paid Social": (.10, -.10, -.08)}

days = pd.date_range("2022-01-01", "2023-12-31")
month_ix = np.asarray((days.year - 2022) * 12 + days.month - 1)
quarter_ix = month_ix // 3
dow = np.asarray(days.dayofweek)


def daily_shape(channel, bumps):
    """Weekday rhythm x smooth drift x day noise x a few promo spikes."""
    drift = np.zeros(len(days))
    for i in range(1, len(days)):
        drift[i] = .75 * drift[i - 1] + rng.normal(0, .06)
    noise = rng.normal(0, .07, len(days))
    spikes = np.zeros(len(days))
    hit = rng.random(len(days)) < bumps
    spikes[hit] = rng.uniform(.35, .95, hit.sum())
    return np.array(WEEKDAY[channel])[dow] * np.exp(drift + noise) * (1 + spikes)


MID = np.array([np.flatnonzero(month_ix == m).mean() for m in range(24)])


def smooth(monthly):
    """Daily curve through the monthly values, so budgets ramp instead of jumping on the 1st."""
    return np.interp(np.arange(len(days)), MID, monthly)


def spread(monthly, shape):
    """Distribute monthly totals over days so each month adds up exactly."""
    shape = shape * np.maximum(smooth(monthly), 1e-9)
    totals = np.bincount(month_ix, shape, minlength=24)
    return np.asarray(monthly)[month_ix] * shape / totals[month_ix]


rows = []
for source, s in SOURCES.items():
    ch = s["channel"]
    paid = ch != "Organic"
    shape = daily_shape(ch, .07 if paid else .015)
    ctr_q = np.array(s["ctr_q"])[quarter_ix]
    if paid:
        ch_month = np.array(SPEND[ch])
        share = np.array(s["share"])[np.arange(24) // 3]
        volume = spread(ch_month * share * 1e6, shape)          # $ per day
        heat = smooth(ch_month / np.median(ch_month))          # spend vs normal
        k_cost, k_cvr, k_ctr = SATURATION[ch]
        cost_x, cvr_x, ctr_x = heat ** k_cost, heat ** k_cvr, heat ** k_ctr
        base_cpm = s["cpm"] if "cpm" in s else s["cpc"] * s["ctr"] * 1000
        cpm = base_cpm * smooth(np.tile(SEASON_CPM, 2)) * cost_x
        if "cpc" in s:                       # search is bought per click
            cpm = cpm * ctr_q * ctr_x
    else:
        volume = spread(np.array(s["impr"]) * 1e6, shape)       # impressions per day
        cvr_x = ctr_x = np.ones(len(days))
        cpm = None

    camps = CAMPAIGNS[source]
    live = np.array([(days >= k["start"]) & (days <= k["end"]) for k in camps], float)
    weight = live * np.array([[k["w"]] for k in camps]) * np.exp(rng.normal(0, .05, live.shape))
    weight /= np.maximum(weight.sum(0), 1e-9)

    for k, w in zip(camps, weight):
        lead = rng.uniform(.52, .66)                             # first ad set gets a bit more
        for name, part, q in zip(k["adsets"], (lead, 1 - lead), (1.05, .94)):
            v = volume * w * part * np.exp(rng.normal(0, .06, len(days)))
            on = v > 0
            n = on.sum()
            if paid:
                spend = np.round(v[on], 2)
                # search is priced per click, so its campaign multiplier applies to CPC, not CPM
                k_cpm = k["cpm"] * (k["ctr"] if "cpc" in s else 1)
                impr = spend / (cpm[on] * k_cpm * np.exp(rng.normal(0, .05, n))) * 1000
            else:
                spend = np.zeros(n)
                impr = v[on]
            impr = np.maximum(np.round(impr), 1).astype(int)
            ctr = s["ctr"] * ctr_q[on] * ctr_x[on] * k["ctr"] * q * np.exp(rng.normal(0, .05, n))
            clicks = rng.binomial(impr, np.minimum(ctr, .6))
            cvr = s["cvr"] * cvr_x[on] * k["cvr"] * q * np.exp(rng.normal(0, .07, n))
            conv = rng.binomial(clicks, np.minimum(cvr, .5))
            views = rng.binomial(impr, np.minimum(k["vvr"] * np.exp(rng.normal(0, .05, n)), .95))
            rows.append(pd.DataFrame({
                "date": days[on], "channel": ch, "data_source": source, "campaign": k["name"],
                "ad_set": name, "impressions": impr, "clicks": clicks, "spend": spend,
                "video_views": views, "conversions": conv}))

df = pd.concat(rows).sort_values(["date", "channel", "data_source", "campaign", "ad_set"], ignore_index=True)

# Sanity checks: fail loudly instead of shipping impossible rows
assert (df.clicks <= df.impressions).all() and (df.conversions <= df.clicks).all()
assert (df.video_views <= df.impressions).all() and (df.spend >= 0).all()
assert not df.duplicated(["date", "campaign", "ad_set"]).any()
assert (df.loc[df.channel == "Organic", "spend"] == 0).all()

OUT.mkdir(exist_ok=True, parents=True)
df.to_csv(OUT / "marketing_data.csv", index=False)

# Compact copy for the web page: one lookup of ad sets + a numeric fact table
key = ["channel", "data_source", "campaign", "ad_set"]
dim = df[key].drop_duplicates().sort_values(key, ignore_index=True)
dim["id"] = dim.index
fact = df.merge(dim, on=key)
fact["day"] = (fact.date - days[0]).dt.days
fact = fact.sort_values(["day", "id"])
(OUT / "ad_sets.json").write_text("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in dim[key].values.tolist()) + "\n]\n")
fact[["day", "id", "impressions", "clicks", "spend", "video_views", "conversions"]].to_csv(OUT / "facts.csv", index=False)
print(f"{len(df):,} rows, {df.campaign.nunique()} campaigns, {df.data_source.nunique()} sources")
