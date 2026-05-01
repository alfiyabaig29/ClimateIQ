# ClimateIQ — Earth's Temperature Intelligence Dashboard

> An AI-powered climate data analysis web application that lets you explore 63 years of global surface temperature change through interactive charts, a world heat map, and a conversational chatbot.


## Preview

| Dashboard | World Map | Country Detail |
|-----------|-----------|----------------|
| Interactive charts with trend lines | Clickable choropleth map | Rich per-country statistics panel |


## What Is ClimateIQ?

ClimateIQ is a full-stack Flask web application that makes climate science **accessible and interactive**. Instead of reading static reports, users can:

- **Ask questions in plain English** — "Compare India vs China vs USA" or "Top 10 hottest countries in 2020"
- **Click any country on a live world map** and see its full warming profile
- **Animate** temperature change across the globe from 1961 to 2024
- **Compare** multiple countries side-by-side on the same chart
- **Explore** decade-by-decade heatmaps, trend correlations, and statistical distributions

The dataset comes from the **IMF / FAO Surface Temperature Change** dataset covering **224 countries and regions from 1961 to 2024**.


##  Features

### Intelligent Chatbot
- Natural language query processing
- Understands requests like *"Show trend for Brazil"*, *"Compare Germany vs France vs UK"*, *"Top 5 hottest in 2015"*
- Provides data-driven text summaries alongside every chart
- Chat history saved per user with the ability to re-run past queries

### Dynamic Charts (Plotly)
| Chart Type | Description |
|---|---|
|  Global Trend | 63-year global average with trend line + 1.5°C Paris target marker |
|  Country Trend | Individual country line chart with peak annotation and regression trend |
|  Country Comparison | Up to 6 countries overlaid on one chart |
|  Top Hottest | Ranked horizontal bar chart for any year |
|  Biggest Change | Countries that warmed the most since 1961 |
|  Statistics | Temperature distribution histogram with mean + Paris target markers |
|  Heatmap | Decade-by-decade heatmap for top 20 warmest countries |
|  Correlation | Scatter plot of 1961 vs 2024 temperatures per country |

### Interactive World Map
- Full choropleth map using Plotly + ISO-3 location codes
- Year slider (1961–2024) to scrub through time
- Animate button to watch warming spread across the globe
- Click any country to open a **rich detail panel** showing:
  - Current temperature change + colored severity label
  - Global ranking badge (#X of 224)
  - Change since 1961, peak year, coolest year
  - Warming rate (°C/year from linear regression)
  - Years above the 1.5°C Paris Agreement target
  - Recent acceleration (last 10 years vs first 10 years)
  - Animated decade-by-decade bar chart
  - Trend arrow with 2050 projection
  - One-click buttons to open full trend in chat or start a comparison

### User Authentication
- Register / Login / Logout
- Passwords hashed with SHA-256
- Sessions managed with Flask
- User data stored in JSON (no database required)

### UI/UX
- **Muted Sage / Forest Green** color palette
- Full **Light Mode / Dark Mode** toggle
- Sidebar with collapsible navigation
- Fully scrollable layout — page scrolls naturally, sidebar is fixed
- Live KPI bar in topbar showing: Avg Δ 2024, Hottest Nation, °C/year, Countries above 1.5°C
- Separate chart zone and conversation zone — no visual overlap
- Modal dialogs for Compare, Country Trend, and Top N inputs with live country autocomplete


## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3, Flask |
| Data Processing | Pandas, NumPy |
| Visualisation | Plotly (Python + JS) |
| Frontend | HTML5, CSS3 (custom), Vanilla JavaScript |
| Fonts | Outfit (Google Fonts), Space Mono |
| Authentication | SHA-256 hashing, Flask sessions |
| Storage | JSON files (no database needed) |
| Dataset | FAO / IMF Surface Temperature Change CSV |


## Project Structure

```
CLIMATEIQ/
│
├── app.py                  # Flask application — routes, API, chart logic
├── climate_clean.csv       # FAO surface temperature dataset (1961–2024)
├── users.json              # User accounts (auto-created, gitignored)
├── chat_history.json       # Per-user chat history (auto-created, gitignored)
├── requirements.txt        # Python dependencies
│
├── templates/
│   ├── index.html          # Main dashboard
│   ├── login.html          # Login page
│   └── register.html       # Registration page
│
└── static/
    ├── style.css           # Full stylesheet (dark + light mode)
    └── script.js           # All frontend logic
```


## Installation & Setup

### Prerequisites
- Python 3.8 or higher
- pip

### 1. Install dependencies
```bash
pip install flask pandas plotly numpy
```

Or using requirements.txt:
```bash
pip install -r requirements.txt
```

### 3. Run the application
```bash
python app.py
```

### 4. Open in browser
```
http://127.0.0.1:5000
```

### 5. Register an account and start exploring!

---

## API Endpoints

| Endpoint | Method | Description |
|---|---|---|
| `/` | GET | Main dashboard (requires login) |
| `/login` | GET, POST | Login page |
| `/register` | GET, POST | Registration page |
| `/logout` | GET | Logout and clear session |
| `/api/chat` | POST | Send a query, get chart + text response |
| `/api/history` | GET | Get current user's chat history |
| `/api/clear_history` | POST | Clear chat history for current user |
| `/api/map_data` | GET | Choropleth data for a given year |
| `/api/country_by_iso3` | GET | Look up country name from ISO3 code |
| `/api/country_detail` | GET | Full statistics for a country + year |
| `/api/stats` | GET | Global KPI stats for the topbar |


## Example Chat Queries

```
Show global temperature trend
Show trend for India
Compare India vs China vs USA vs Russia
Top 10 hottest countries in 2020
Top 5 hottest countries in 1990
Which countries warmed the most since 1961
Show statistics
Show heatmap
Show scatter correlation
```

## Dataset

- **Source**: FAO (Food and Agriculture Organization of the United Nations) / IMF Climate Change Indicators
- **Metric**: Mean Surface Temperature Change (°C) relative to 1951–1980 baseline
- **Coverage**: 224 countries and regions
- **Time range**: 1961 – 2024 (64 years)
- **Format**: CSV (wide format, one row per country, one column per year)


---

## Author

Built as a student project combining **data science**, **web development**, and **conversational AI** to make complex climate data accessible and understandable to everyone.


## Acknowledgements

- Climate data provided by the **Food and Agriculture Organization (FAO)**
- Charts powered by **Plotly**
- Web framework: **Flask** by Pallets Projects
- Fonts: **Google Fonts** (Outfit, Space Mono)


> *"The planet is warming. ClimateIQ helps you see exactly how much, where, and how fast."*