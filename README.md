# Marketing Insights dashboard

Interactive recreation of a cross-channel marketing executive summary, built on sample data for a fictional electronics retailer.

## What it shows

- **KPI cards:** spend, CPM, CTR, CPC, video views, impressions, conversions and conversion rate, each compared with the previous period.
- **Performance tables:** by channel, data source and campaign. Click a row to filter the whole page.
- **Trend chart:** by quarter, month or week, for any metric.
- **Filters:** data source, channel, campaign, ad set and date range.

## The data

`generate_data.py` creates two years of daily data at ad set level: 35,784 rows, 12 data sources and 47 campaigns.

1. Monthly spend per channel is set first, then split across sources, campaigns and ad sets.
2. Impressions, clicks and conversions are derived from CPM, CTR and conversion rates, so the metrics always agree.
3. When a channel spends well above its usual level, its costs rise and its conversion rate falls.

CPM, CPC and CPA use paid media only, because organic traffic has no spend.

## Files

| File | Contents |
| --- | --- |
| `index.html` | The dashboard, with its data included |
| `marketing_data.csv` | Full dataset |
| `generate_data.py` | Script that generates the data (needs numpy and pandas) |
