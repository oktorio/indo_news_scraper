\
import argparse, logging, re, sqlite3, os, csv, time
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional
from urllib.parse import urlparse
import tldextract, yaml, requests, feedparser, schedule
from bs4 import BeautifulSoup
from dateutil import parser as dateparser

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
    handlers=[logging.FileHandler("scraper.log", encoding="utf-8"), logging.StreamHandler()])

HERE = os.path.dirname(os.path.abspath(__file__))

def load_config(path: str) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def load_lexicon(path: str) -> Dict[str, int]:
    sentiments = {}
    with open(path, "r", encoding="utf-8") as f:
        for row in csv.reader(f):
            if not row or row[0].startswith("#"): continue
            if len(row) < 2: continue
            try: sentiments[row[0].strip().lower()] = int(row[1])
            except: pass
    return sentiments

def ensure_db(db_path: str):
    con = sqlite3.connect(db_path)
    cur = con.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS news_items(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        url TEXT UNIQUE, title TEXT, summary TEXT,
        published_at TEXT, source TEXT,
        sentiment TEXT, matched_keywords TEXT,
        created_at TEXT);""")
    con.commit(); con.close()

def normalize_text(s: Optional[str]) -> str:
    if not s: return ""
    s = BeautifulSoup(s, "html5lib").get_text(" ", strip=True)
    return re.sub(r"\s+", " ", s).strip()

def detect_sentiment(text: str, lexicon: Dict[str, int]) -> str:
    t = text.lower(); score=0
    for k,v in lexicon.items():
        if k in t: score += v
    return "positive" if score>0 else "negative" if score<0 else "neutral"

def extract_domain(url: str) -> str:
    ext = tldextract.extract(url)
    return f"{ext.domain}.{ext.suffix}" if ext.domain and ext.suffix else url

def url_domain(url: str) -> str:
    try:
        netloc = urlparse(url).netloc.lower()
        if netloc.startswith("www."): netloc=netloc[4:]
        return netloc
    except: return ""

def allowed_by_domain_and_path(url: str, cfg: dict) -> bool:
    dom = url_domain(url); filters = cfg.get("filters", {})
    allow_domains=set(d.lower() for d in filters.get("allow_domains",[]) if d)
    if allow_domains and not any(dom==d or dom.endswith("."+d) for d in allow_domains): return False
    dpal=filters.get("domain_path_allow",{}); allow_paths=[]
    candidates=[dom]; 
    if "." in dom: candidates.append(".".join(dom.split(".")[-2:]))
    for c in candidates:
        if c in dpal: allow_paths=dpal[c]; break
    if allow_paths:
        path=urlparse(url).path.lower()
        if not any(seg in path for seg in allow_paths): return False
    return True

def word_boundary_contains(text: str, term: str) -> bool:
    return re.search(r"\b"+re.escape(term.lower())+r"\b", text.lower()) is not None

def match_and_score(title: str, summary: str, url: str, cfg: dict):
    text=f"{title} {summary}".lower()
    # Hard exclude
    for bad in cfg.get("filters",{}).get("hard_exclude",[]):
        if bad and bad.lower() in text: return False,{"reason":"hard_exclude"}
    if not allowed_by_domain_and_path(url,cfg): return False,{"reason":"domain/path not allowed"}
    kw=cfg.get("keywords",{})
    include=kw.get("include",[]); exclude=kw.get("exclude",[])
    gaz=cfg.get("gazetteers",{})
    g_fin_terms=gaz.get("finance_terms",[]); g_fin_entities=gaz.get("finance_entities",[])
    score=0; hits=set(); title_low=title.lower()
    for t in g_fin_entities:
        if word_boundary_contains(title_low,t): score+=3; hits.add(t)
        elif t in text: score+=2; hits.add(t)
    for t in g_fin_terms:
        if word_boundary_contains(title_low,t): score+=2; hits.add(t)
        elif t in text: score+=1; hits.add(t)
    for inc in include:
        if inc.lower() in text: score+=1; hits.add(inc)
    for bad in exclude:
        if bad.lower() in text: return False,{"reason":"exclude"}
    for g in cfg.get("filters",{}).get("require_groups",[]):
        terms=g_fin_terms if g=="finance_terms" else g_fin_entities if g=="finance_entities" else []
        if not any(word_boundary_contains(text,t) for t in terms): return False,{"reason":"missing_group"}
    if score < int(cfg.get("filters",{}).get("min_score",2)): return False,{"reason":"low_score","score":score}
    return True,{"score":score,"hits":sorted(hits)}

def parse_entry(entry):
    url=entry.get("link") or ""; title=normalize_text(entry.get("title"))
    summary=normalize_text(entry.get("summary") or entry.get("description") or "")
    published_at=None
    if entry.get("published"):
        try:
            dt=dateparser.parse(entry["published"]); 
            if dt.tzinfo is None: dt=dt.replace(tzinfo=timezone.utc)
            published_at=dt.astimezone(timezone.utc).isoformat()
        except: published_at=None
    return {"url":url,"title":title,"summary":summary,"published_at":published_at}

def fetch_feed(url,user_agent,max_items):
    headers={"User-Agent":user_agent,"Accept":"text/html","Accept-Language":"id,en;q=0.8"}
    try:
        resp=requests.get(url,headers=headers,timeout=25); resp.raise_for_status()
    except Exception as e:
        logging.warning("Gagal fetch %s: %s",url,e); return []
    parsed=feedparser.parse(resp.content)
    return [parse_entry(e) for e in parsed.entries[:max_items]]

def save_items(db_path:str,items:List[Dict[str,Any]]):
    con=sqlite3.connect(db_path); cur=con.cursor()
    now=datetime.now(timezone.utc).isoformat(); ins=0
    for it in items:
        try:
            cur.execute("""INSERT OR IGNORE INTO news_items
                (url,title,summary,published_at,source,sentiment,matched_keywords,created_at)
                VALUES(?,?,?,?,?,?,?,?)""",
                (it["url"],it["title"],it["summary"],it.get("published_at"),
                 it["source"],it["sentiment"],",".join(it.get("matched_keywords",[])),now))
            if cur.rowcount>0: ins+=1
        except Exception as e: logging.warning("Gagal simpan %s: %s",it.get("url"),e)
    con.commit(); con.close(); logging.info("Tersimpan: %d item baru",ins)

def scrape_once(cfg,lexicon):
    ensure_db(cfg["app"]["db_path"]); collected=[]
    for feed in cfg.get("feeds",[]):
        logging.info("Ambil feed: %s",feed)
        entries=fetch_feed(feed,cfg["app"]["user_agent"],cfg["app"].get("max_items_per_feed",30))
        for e in entries:
            if not e["url"] or not e["title"]: continue
            ok,info=match_and_score(e["title"],e["summary"],e["url"],cfg)
            if not ok: continue
            senti=detect_sentiment(f"{e['title']} {e['summary']}",lexicon)
            item={**e,"source":extract_domain(e["url"]),"sentiment":senti,"matched_keywords":list(info.get("hits",[]))}
            collected.append(item)
            logging.info("MATCH [%s|%s] %s",senti,item["source"],item["title"])
    if collected: save_items(cfg["app"]["db_path"],collected)
    else: logging.info("Tidak ada item yang cocok.")

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--config",default="config.yaml")
    ap.add_argument("--once",action="store_true"); args=ap.parse_args()
    cfg=load_config(args.config)
    lex=load_lexicon(os.path.join(HERE,"sentiment_lexicon_id.csv"))
    if args.once: scrape_once(cfg,lex); return
    if cfg["app"].get("run_on_start",True): scrape_once(cfg,lex)
    interval=float(cfg["app"].get("scrape_interval_hours",3))
    schedule.every(interval).hours.do(scrape_once,cfg=cfg,lexicon=lex)
    while True:
        schedule.run_pending(); time.sleep(5)

if __name__=="__main__": main()
