# Indo News Scraper

A Python-based **news scraper for Indonesian financial & banking industry topics**.  
It collects news articles from multiple Indonesian online media (via RSS feeds), filters them using domain/section whitelists and finance-related keywords, assigns a simple sentiment score, and stores them in SQLite.

## ✨ Features
- **Multi-source scraping**: pulls from official RSS feeds (Detik, CNN Indonesia, CNBC Indonesia, Katadata, Bisnis, Antara, etc.).
- **Filtering**:  
  - Keyword scoring (finance terms & finance entities).  
  - Domain and section whitelist (e.g., `/finance`, `/ekonomi`, `/market`).  
  - Hard-exclude topics (entertainment, travel, gossip, etc.).  
  - Duplicate prevention using `url UNIQUE`.
- **Data stored in SQLite** (`news.db`): fields include title, summary, URL, date, source domain, matched keywords, and sentiment.
- **Sentiment analysis**: lexicon-based (positive / negative / neutral).
- **Scheduling**: automatic scraping every N hours (configurable).
- **Logging**: outputs to both console and `scraper.log`.
- **Export**: simple CSV export (`export_csv.py`).
- **Extensible**: easy to add feeds, keywords, or switch to a machine learning sentiment model.

## 📂 Project Structure
```
indo_news_scraper/
│
├── main.py                  # main scraper script
├── config.yaml              # configuration (feeds, keywords, filters, schedule)
├── sentiment_lexicon_id.csv # sentiment dictionary
├── export_csv.py            # utility to export DB to CSV
├── requirements.txt         # Python dependencies
├── scraper.log              # log file (auto-generated)
└── news.db                  # SQLite database (auto-generated)
```

## ⚙️ Installation
```bash
# Clone this repository
git clone https://github.com/yourusername/indo_news_scraper.git
cd indo-news-scraper

# Create a virtual environment (recommended)
python -m venv .venv
source .venv/bin/activate      # Linux / Mac
.venv\Scripts\activate         # Windows

# Install dependencies
pip install -r requirements.txt
```

## 🚀 Usage

### Run once
```bash
python main.py --once
```

### Run as a scheduled scraper
```bash
python main.py
```
This will scrape every `scrape_interval_hours` (set in `config.yaml`).

### Export results to CSV
```bash
python export_csv.py
```
Creates `news_export.csv` with all scraped data.

## 🔑 Configuration (`config.yaml`)
- `app.scrape_interval_hours` → how often to scrape (in hours).
- `feeds` → list of RSS feed URLs.
- `keywords.include` / `keywords.exclude` → additional keyword filters.
- `filters` → advanced filters (min_score, required groups, domain whitelist).
- `gazetteers.finance_terms` → finance-related terms.
- `gazetteers.finance_entities` → bank & regulator entities.

## 📊 Database Schema
Table: `news_items`
- `id` (PK)
- `url` (UNIQUE)
- `title`
- `summary`
- `published_at`
- `source`
- `sentiment`
- `matched_keywords`
- `created_at`

## 🔒 Duplicate Prevention
- Articles are deduplicated by **URL** (SQLite `UNIQUE` constraint).  
- Optional improvement: normalize URLs or add title+summary hash.

## 📌 Notes
- Uses RSS to respect robots.txt and reduce blocking.
- Some sites (e.g., Tempo) may block scraping → adjust `user_agent` in `config.yaml`.
- Sentiment analysis is **lexicon-based** (lightweight). You can replace with a local model (e.g., IndoBERT Sentiment) for better accuracy.
- Works offline after feeds are retrieved.
