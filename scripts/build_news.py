#!/usr/bin/env python3
"""Build trusted football news JSON for GitHub Pages.

The script stores titles, feed excerpts, metadata, Thai summaries, and links only.
It never copies full articles.
"""
from __future__ import annotations
import datetime as dt
import concurrent.futures
import email.utils
import hashlib
import html
import json
import os
import random
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "news.json"
STATS_OUTPUT = ROOT / "data" / "stats.json"
MAX_ARTICLES = int(os.getenv("MAX_ARTICLES", "180"))
FOOTBALL_DATA_API_KEY = os.getenv("FOOTBALL_DATA_API_KEY", "")

# The "big 5" European leagues -- codes per football-data.org's v4 lookup table.
# Together these cover every club in TEAMS (Premier League clubs live in PL, Real
# Madrid/Barcelona in PD, Bayern in BL1); Serie A and Ligue 1 are included for full
# 5-league coverage per the "all teams in the 5 big leagues" scope.
LEAGUES = [
    {"code":"PL","name":"Premier League","country":"England"},
    {"code":"PD","name":"La Liga","country":"Spain"},
    {"code":"BL1","name":"Bundesliga","country":"Germany"},
    {"code":"SA","name":"Serie A","country":"Italy"},
    {"code":"FL1","name":"Ligue 1","country":"France"},
]
USER_AGENT = "FootballIntelligenceHub/1.0 (+GitHub Pages personal RSS reader)"

TEAMS = [
    {"id":"man-utd","name":"Manchester United","short":"Man Utd","kind":"club","league":"PL","aliases":["manchester united","man utd","man united","red devils"]},
    {"id":"man-city","name":"Manchester City","short":"Man City","kind":"club","league":"PL","aliases":["manchester city","man city","cityzens"]},
    {"id":"liverpool","name":"Liverpool","short":"Liverpool","kind":"club","league":"PL","aliases":["liverpool","lfc","reds"]},
    {"id":"spurs","name":"Tottenham Hotspur","short":"Spurs","kind":"club","league":"PL","aliases":["tottenham","tottenham hotspur","spurs"]},
    {"id":"arsenal","name":"Arsenal","short":"Arsenal","kind":"club","league":"PL","aliases":["arsenal","gunners"]},
    {"id":"chelsea","name":"Chelsea","short":"Chelsea","kind":"club","league":"PL","aliases":["chelsea","blues"]},
    {"id":"newcastle","name":"Newcastle United","short":"Newcastle","kind":"club","league":"PL","aliases":["newcastle united","newcastle","magpies"]},
    {"id":"aston-villa","name":"Aston Villa","short":"Aston Villa","kind":"club","league":"PL","aliases":["aston villa","villa"]},
    {"id":"real-madrid","name":"Real Madrid","short":"Real Madrid","kind":"club","league":"PD","aliases":["real madrid","los blancos"]},
    {"id":"barcelona","name":"FC Barcelona","short":"Barcelona","kind":"club","league":"PD","aliases":["fc barcelona","barcelona","barça","barca"]},
    {"id":"bayern","name":"Bayern Munich","short":"Bayern","kind":"club","league":"BL1","aliases":["bayern munich","bayern münchen","bayern"]},
    {"id":"england","name":"England","short":"England","kind":"nation","aliases":["england national team","england","three lions"]},
    {"id":"spain","name":"Spain","short":"Spain","kind":"nation","aliases":["spain national team","la roja","spain"]},
    {"id":"germany","name":"Germany","short":"Germany","kind":"nation","aliases":["germany national team","die mannschaft","germany"]},
    {"id":"france","name":"France","short":"France","kind":"nation","aliases":["france national team","les bleus","france"]},
    {"id":"argentina","name":"Argentina","short":"Argentina","kind":"nation","aliases":["argentina national team","la albiceleste","argentina"]},
    {"id":"brazil","name":"Brazil","short":"Brazil","kind":"nation","aliases":["brazil national team","seleção","selecao","brazil"]},
    {"id":"portugal","name":"Portugal","short":"Portugal","kind":"nation","aliases":["portugal national team","portugal"]},
    {"id":"netherlands","name":"Netherlands","short":"Netherlands","kind":"nation","aliases":["netherlands national team","oranje","netherlands","holland"]},
    {"id":"italy","name":"Italy","short":"Italy","kind":"nation","aliases":["italy national team","azzurri","italy"]},
    {"id":"thailand","name":"Thailand","short":"Thailand","kind":"nation","aliases":["thailand national team","ช้างศึก","ทีมชาติไทย","thailand"]},
]

OFFICIAL_DOMAINS = {
    "manutd.com":"Manchester United","mancity.com":"Manchester City","liverpoolfc.com":"Liverpool FC",
    "tottenhamhotspur.com":"Tottenham Hotspur","arsenal.com":"Arsenal","chelseafc.com":"Chelsea FC",
    "newcastleunited.com":"Newcastle United","avfc.co.uk":"Aston Villa","realmadrid.com":"Real Madrid",
    "fcbarcelona.com":"FC Barcelona","fcbayern.com":"FC Bayern","fifa.com":"FIFA","uefa.com":"UEFA",
    "thefa.com":"The FA","rfef.es":"RFEF","dfb.de":"DFB","fff.fr":"FFF","afa.com.ar":"AFA",
    "cbf.com.br":"CBF","fpf.pt":"FPF","onsoranje.nl":"KNVB","figc.it":"FIGC","fathailand.org":"FA Thailand",
}

TRUSTED_SOURCES = [
    {"name":"Reuters","domains":["reuters.com"],"tier":"tier1","score":98},
    {"name":"Associated Press","domains":["apnews.com"],"tier":"tier1","score":97},
    {"name":"BBC Sport","domains":["bbc.com","bbc.co.uk"],"tier":"tier1","score":96},
    {"name":"The Athletic","domains":["nytimes.com"],"name_patterns":["The Athletic"],"tier":"tier1","score":94},
    {"name":"Sky Sports","domains":["skysports.com"],"tier":"tier1","score":93},
    {"name":"The Guardian","domains":["theguardian.com"],"tier":"tier1","score":92},
    {"name":"ESPN","domains":["espn.com"],"tier":"tier1","score":91},
    {"name":"The Telegraph","domains":["telegraph.co.uk"],"tier":"tier2","score":89},
    {"name":"The Times","domains":["thetimes.com"],"tier":"tier2","score":89},
    {"name":"CBS Sports","domains":["cbssports.com"],"tier":"tier2","score":86},
    {"name":"The Independent","domains":["independent.co.uk"],"tier":"tier2","score":85},
    {"name":"Le Monde","domains":["lemonde.fr"],"tier":"tier2","score":86},
]

DIRECT_FEEDS = [
    {"name":"BBC Sport","url":"https://feeds.bbci.co.uk/sport/football/rss.xml","tier":"tier1","score":96},
    {"name":"The Guardian","url":"https://www.theguardian.com/football/rss","tier":"tier1","score":92},
]

JOURNALISTS = [
    {"name":"David Ornstein","outlet":"The Athletic","focus":"Transfers and major Premier League stories"},
    {"name":"Simon Stone","outlet":"BBC Sport","focus":"Manchester United and English football"},
    {"name":"Laurie Whitwell","outlet":"The Athletic","focus":"Manchester United"},
    {"name":"James Ducker","outlet":"The Telegraph","focus":"Manchester clubs"},
    {"name":"Sam Lee","outlet":"The Athletic","focus":"Manchester City"},
    {"name":"Paul Joyce","outlet":"The Times","focus":"Liverpool and North West football"},
    {"name":"James Pearce","outlet":"The Athletic","focus":"Liverpool"},
    {"name":"Charlie Eccleshare","outlet":"The Athletic","focus":"Tottenham Hotspur"},
    {"name":"James McNicholas","outlet":"The Athletic","focus":"Arsenal"},
    {"name":"Liam Twomey","outlet":"The Athletic","focus":"Chelsea"},
    {"name":"Luke Edwards","outlet":"The Telegraph","focus":"Newcastle United"},
    {"name":"George Caulkin","outlet":"The Athletic","focus":"Newcastle United"},
    {"name":"Jacob Tanswell","outlet":"The Athletic","focus":"Aston Villa"},
    {"name":"Mario Cortegana","outlet":"The Athletic","focus":"Real Madrid"},
    {"name":"Sid Lowe","outlet":"The Guardian","focus":"Spanish football"},
    {"name":"Pol Ballús","outlet":"The Athletic","focus":"Barcelona"},
    {"name":"Raphael Honigstein","outlet":"The Athletic","focus":"German football and Bayern"},
    {"name":"Julien Laurens","outlet":"ESPN","focus":"French and European football"},
]

SEARCH_QUERIES = [
    '"Manchester United" when:3d','"Manchester City" when:3d','Liverpool football when:3d',
    '"Tottenham Hotspur" OR Spurs when:3d','Arsenal football when:3d','Chelsea football when:3d',
    '"Newcastle United" when:3d','"Aston Villa" when:3d','"Real Madrid" when:3d',
    '"FC Barcelona" OR Barcelona football when:3d','"Bayern Munich" when:3d',
    '"England national team" football when:3d','"Spain national team" football when:3d',
    '"Germany national team" football when:3d','"France national team" football when:3d',
    '"Argentina national team" football when:3d','"Brazil national team" football when:3d',
    '"Portugal national team" football when:3d','"Netherlands national team" football when:3d',
    '"Italy national team" football when:3d','"Thailand national team" football when:7d',
    'football transfer Reuters OR BBC OR "The Athletic" when:2d',
    'football tactics analysis interview when:3d','FIFA OR UEFA national teams football when:3d',
    'site:reuters.com soccer when:3d','site:apnews.com soccer when:3d','site:bbc.co.uk/sport/football when:3d',
]

SEARCH_QUERIES += [
    f'site:{domain} football when:7d'
    for domain in [
        'manutd.com','mancity.com','liverpoolfc.com','tottenhamhotspur.com','arsenal.com',
        'chelseafc.com','newcastleunited.com','avfc.co.uk','realmadrid.com','fcbarcelona.com',
        'fcbayern.com','fifa.com','uefa.com','thefa.com','fathailand.org'
    ]
]

# Dedicated analysis/long-read sourcing: looser recency windows (analysis pieces age
# slower than breaking news) and targeted at outlets/phrasing associated with tactical
# breakdowns, interviews and features rather than transfer or match-report wire copy.
SEARCH_QUERIES += [
    'site:nytimes.com/athletic tactical analysis football when:6d',
    'site:theguardian.com/football tactics OR analysis when:6d',
    'site:espn.com soccer analysis OR tactics when:6d',
    'site:skysports.com football analysis when:6d',
    'site:telegraph.co.uk football analysis when:6d',
    'site:thetimes.com football analysis when:6d',
    '"tactical analysis" football when:6d',
    'football "long read" OR "in-depth" when:7d',
    'football interview exclusive when:5d',
    'football "why" tactics explained when:6d',
    'Premier League OR "Champions League" tactical trends when:7d',
]

# Broad per-league coverage for the ~89 non-priority clubs added by
# build_full_team_roster() -- those clubs have no dedicated per-team query (that only
# exists for the 11 curated priority clubs, see the SEARCH_QUERIES block above), so
# without this they'd only be tagged when they happen to show up in an unrelated query.
# One query per big-5 league is enough to surface most clubs in it, tagged after the
# fact via classify_teams() against the full roster.
SEARCH_QUERIES += [
    '"Premier League" football when:1d',
    '"La Liga" football when:1d',
    'Bundesliga football when:1d',
    '"Serie A" football when:1d',
    '"Ligue 1" football when:1d',
]

TRANSFER_WORDS = re.compile(r"\b(transfer|sign(?:ed|ing)?|deal|bid|offer|target|interest(?:ed)?|talks|negotiat|medical|contract|loan|move|fee|release clause|window)\b", re.I)
ANALYSIS_WORDS = re.compile(r"\b(analysis|tactical|tactics|inside|explained|why|feature|interview|exclusive|long read|profile|opinion)\b", re.I)
INJURY_WORDS = re.compile(r"\b(injur|fitness|hamstring|ankle|knee|surgery|ruled out|doubt)\b", re.I)
SQUAD_WORDS = re.compile(r"\b(squad|call-up|called up|selection|roster)\b", re.I)
MATCH_WORDS = re.compile(r"\b(match|game|fixture|final|semi-final|quarter-final|qualifier|friendly|beat|defeat|win|draw)\b", re.I)
BREAKING_WORDS = re.compile(r"\b(breaking|official|confirmed|announces?|statement)\b", re.I)
OFFICIAL_CONFIRM_WORDS = re.compile(r"\b(has signed|have signed|signs for|announced the signing|officially joined|contract until|completes transfer)\b", re.I)
STRONG_REPORT_WORDS = re.compile(r"\b(advanced talks|agreement in principle|set to|close to|expected to|medical|finalising|finalizing)\b", re.I)
DEVELOPING_WORDS = re.compile(r"\b(in talks|considering|interested|targeting|monitoring|exploring|bid|offer)\b", re.I)


def clean_text(value: str | None) -> str:
    if not value: return ""
    value = html.unescape(value)
    value = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def fetch(url: str, attempts: int = 4, timeout: int = 25) -> bytes:
    last_error: Exception | None = None
    for attempt in range(1, attempts + 1):
        request = urllib.request.Request(url, headers={"User-Agent":USER_AGENT,"Accept":"application/rss+xml, application/xml, text/xml, */*"})
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.read()
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError) as error:
            last_error = error
            if attempt < attempts: time.sleep(min(12,1.4*2**(attempt-1))+random.random())
    raise RuntimeError(f"Fetch failed: {url}: {last_error}")


def parse_date(value: str | None) -> str:
    if not value: return dt.datetime.now(dt.timezone.utc).isoformat()
    try:
        parsed=email.utils.parsedate_to_datetime(value)
        if parsed.tzinfo is None: parsed=parsed.replace(tzinfo=dt.timezone.utc)
        return parsed.astimezone(dt.timezone.utc).isoformat()
    except Exception:
        try: return dt.datetime.fromisoformat(value.replace("Z","+00:00")).astimezone(dt.timezone.utc).isoformat()
        except Exception: return dt.datetime.now(dt.timezone.utc).isoformat()


def find_text(node: ET.Element, names: list[str]) -> str:
    for child in node.iter():
        if child.tag.split("}")[-1].lower() in names and child.text: return child.text.strip()
    return ""


def find_link(node: ET.Element) -> str:
    for child in node.iter():
        if child.tag.split("}")[-1].lower()=="link":
            if child.text and child.text.strip().startswith("http"): return child.text.strip()
            if child.attrib.get("href","").startswith("http"): return child.attrib["href"]
    return find_text(node,["guid"])


def parse_feed(data: bytes, fallback_source: str = "") -> list[dict[str,Any]]:
    root=ET.fromstring(data)
    items=[node for node in root.iter() if node.tag.split("}")[-1].lower() in {"item","entry"}]
    result=[]
    for item in items:
        title=clean_text(find_text(item,["title"]));url=find_link(item)
        description=clean_text(find_text(item,["description","summary","content","encoded"]))
        published=find_text(item,["pubdate","published","updated","date"])
        author=clean_text(find_text(item,["author","creator","name"]))
        source_name,source_url=fallback_source,""
        for child in item.iter():
            if child.tag.split("}")[-1].lower()=="source":
                source_name=clean_text(child.text) or source_name;source_url=child.attrib.get("url","")
        if title and url: result.append({"title":title,"url":url,"description":description[:600],"publishedAt":parse_date(published),"author":author,"feedSourceName":source_name,"feedSourceUrl":source_url})
    return result


def domain_of(url: str) -> str:
    try: return urllib.parse.urlparse(url).netloc.lower().split(":")[0].removeprefix("www.")
    except Exception: return ""


def match_source(item: dict[str,Any], direct: dict[str,Any] | None = None) -> dict[str,Any] | None:
    if direct: return {"name":direct["name"],"tier":direct["tier"],"score":direct["score"],"domain":domain_of(direct["url"]),"feed":direct["url"]}
    source_domain=domain_of(item.get("feedSourceUrl",""));source_name=item.get("feedSourceName","")
    for domain,name in OFFICIAL_DOMAINS.items():
        if source_domain==domain or source_domain.endswith("."+domain): return {"name":name,"tier":"official","score":100,"domain":domain}
    for source in TRUSTED_SOURCES:
        domain_match=any(source_domain==domain or source_domain.endswith("."+domain) for domain in source.get("domains",[]))
        name_match=any(pattern.lower() in source_name.lower() for pattern in source.get("name_patterns",[]))
        if domain_match or name_match: return {"name":source["name"],"tier":source["tier"],"score":source["score"],"domain":source_domain}
    return None


def classify_teams(text: str) -> tuple[list[str],list[str]]:
    lower=text.lower();clubs=[];nations=[]
    for team in TEAMS:
        if any(alias.lower() in lower for alias in team["aliases"]): (clubs if team["kind"]=="club" else nations).append(team["id"])
    return sorted(set(clubs)),sorted(set(nations))


def classify_category(text: str, nations: list[str]) -> str:
    if TRANSFER_WORDS.search(text): return "transfer"
    if INJURY_WORDS.search(text): return "injury"
    if SQUAD_WORDS.search(text): return "squad"
    if ANALYSIS_WORDS.search(text):
        if re.search(r"\b(tactical|tactics)\b",text,re.I): return "tactical"
        if re.search(r"\binterview\b",text,re.I): return "interview"
        if re.search(r"\b(feature|profile|inside|long read)\b",text,re.I): return "feature"
        return "analysis"
    if MATCH_WORDS.search(text): return "match"
    if nations: return "international"
    return "news"


def classify_certainty(text: str, tier: str, category: str) -> str:
    if category!="transfer": return "not_applicable"
    if tier=="official" and (OFFICIAL_CONFIRM_WORDS.search(text) or BREAKING_WORDS.search(text)): return "official"
    if OFFICIAL_CONFIRM_WORDS.search(text) and tier=="tier1": return "confirmed"
    if STRONG_REPORT_WORDS.search(text) and tier in {"tier1","tier2"}: return "strong_report"
    if DEVELOPING_WORDS.search(text): return "developing"
    return "rumor"


def importance_score(article: dict[str,Any]) -> int:
    score=45+{"official":25,"tier1":18,"tier2":10}.get(article["sourceTier"],0)
    if article["isBreaking"]: score+=12
    if article["category"]=="transfer": score+=5
    if len(article["teams"])+len(article["nations"])>1: score+=3
    age=(dt.datetime.now(dt.timezone.utc)-dt.datetime.fromisoformat(article["publishedAt"])).total_seconds()/3600
    return max(1,min(100,score-min(18,int(age/8))))


def article_id(url: str,title: str) -> str: return hashlib.sha1(f"{url}|{title}".encode()).hexdigest()[:16]
def title_key(title: str) -> str:
    words=re.sub(r"[^a-z0-9 ]"," ",title.lower());words=re.sub(r"\b(the|a|an|and|or|to|of|for|in|on|at|with|from|live|latest)\b"," ",words)
    return " ".join(words.split())[:160]
def fallback_summary(article: dict[str,Any]) -> str:
    text=article.get("description","").strip()
    return (text[:280]+("…" if len(text)>280 else "")) if text else article["title"]


# No AI translation provider is wired up yet. This used to call GitHub Models, which
# was permanently retired 2026-07-30 (see git history/commit messages for the
# investigation) -- that call never actually worked, it just silently fell back to
# English every run. Rather than reach for another provider blind, this is deliberately
# left as a no-AI state for now: summaryEn carries the real (cleaned) English text and
# summaryTh is an honest placeholder, not a fake translation. Swap summarize_articles
# below for a real translator call when one is chosen.


def collect_articles() -> list[dict[str,Any]]:
    jobs: list[tuple[str, dict[str,Any] | None]] = []
    for feed in DIRECT_FEEDS:
        jobs.append((feed["url"], feed))
    for query in SEARCH_QUERIES:
        url = "https://news.google.com/rss/search?" + urllib.parse.urlencode({
            "q":query,"hl":"en-GB","gl":"GB","ceid":"GB:en"
        })
        jobs.append((url, None))

    def run_job(job: tuple[str, dict[str,Any] | None]):
        url,direct=job
        try:
            return [(item,direct) for item in parse_feed(fetch(url,attempts=2,timeout=12), direct["name"] if direct else "")]
        except Exception as error:
            print(f"Feed failed {url}: {error}")
            return []

    raw=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as executor:
        for index,items in enumerate(executor.map(run_job,jobs),1):
            raw.extend(items)
            print(f"Fetched source {index}/{len(jobs)}: {len(items)} items")

    articles=[];seen_urls=set();seen_titles=set();cutoff=dt.datetime.now(dt.timezone.utc)-dt.timedelta(days=8)
    for item,direct in raw:
        source=match_source(item,direct)
        if not source: continue
        published=dt.datetime.fromisoformat(item["publishedAt"])
        if published<cutoff: continue
        title=re.sub(r"\s+-\s+[^-]{2,45}$","",item["title"]).strip() if not direct else item["title"]
        key=title_key(title)
        if item["url"] in seen_urls or key in seen_titles: continue
        seen_urls.add(item["url"]);seen_titles.add(key)
        text=f"{title} {item.get('description','')}";clubs,nations=classify_teams(text)
        if not clubs and not nations and not re.search(r"\b(football|soccer|premier league|champions league|world cup|euro|uefa|fifa|la liga|bundesliga)\b",text,re.I): continue
        category=classify_category(text,nations);certainty=classify_certainty(text,source["tier"],category);trust=source["score"]
        if item.get("author") and any(p["name"].lower() in item["author"].lower() for p in JOURNALISTS): trust=min(100,trust+2)
        article={"id":article_id(item["url"],title),"title":title,"url":item["url"],"description":item.get("description",""),"publishedAt":item["publishedAt"],"author":item.get("author",""),"sourceName":source["name"],"sourceTier":source["tier"],"sourceDomain":source.get("domain",""),"trustScore":trust,"teams":clubs,"nations":nations,"category":category,"certainty":certainty,"isBreaking":bool(BREAKING_WORDS.search(text)),"summaryEn":"","summaryTh":"","translated":False,"importance":0}
        article["importance"]=importance_score(article);articles.append(article)
    articles.sort(key=lambda a:(a["importance"],a["publishedAt"]),reverse=True)
    # A single global importance sort crowds out analysis/tactical/interview/feature
    # pieces almost entirely -- they score lower than breaking transfer/match news, so
    # even when the search queries above surface plenty of them, the top-N cut below
    # would otherwise leave the analysis views nearly empty. Reserve a slice of the cap
    # for the best analysis-like content regardless of how it stacks up against
    # transfer/match importance, fill the rest from the overall ranking, and re-sort.
    analysis_categories={"analysis","tactical","interview","feature"}
    reserved=max(0,min(len(articles),MAX_ARTICLES//4))
    top_analysis=[a for a in articles if a["category"] in analysis_categories][:reserved]
    reserved_ids={a["id"] for a in top_analysis}
    remaining=[a for a in articles if a["id"] not in reserved_ids]
    selected=(top_analysis+remaining)[:MAX_ARTICLES]
    selected.sort(key=lambda a:(a["importance"],a["publishedAt"]),reverse=True)
    return selected


def summarize_articles(articles: list[dict[str,Any]]) -> None:
    for article in articles:
        article["summaryEn"]=fallback_summary(article)
        article["summaryTh"]="ยังไม่มีคำแปลภาษาไทยสำหรับข่าวนี้"
        article["translated"]=False


def source_catalog() -> list[dict[str,Any]]:
    result=[{"name":name,"domain":domain,"tier":"official","score":100} for domain,name in OFFICIAL_DOMAINS.items()]
    result += [{"name":s["name"],"domain":", ".join(s.get("domains",[])),"tier":s["tier"],"score":s["score"]} for s in TRUSTED_SOURCES]
    return sorted(result,key=lambda x:(x["tier"],-x["score"],x["name"]))


def call_football_data(path: str) -> dict[str,Any] | None:
    if not FOOTBALL_DATA_API_KEY: return None
    request=urllib.request.Request(f"https://api.football-data.org/v4/{path}",headers={"X-Auth-Token":FOOTBALL_DATA_API_KEY,"Accept":"application/json"})
    try:
        with urllib.request.urlopen(request,timeout=20) as response: return json.loads(response.read().decode())
    except urllib.error.HTTPError as error:
        try: detail=error.read().decode("utf-8","replace")
        except Exception: detail="<could not read response body>"
        print(f"football-data.org request failed: HTTP {error.code} {error.reason} for {path}. Response: {detail[:500]}")
        return None
    except urllib.error.URLError as error:
        print(f"football-data.org request failed: network error for {path}: {error.reason}")
        return None
    except Exception as error:
        print(f"football-data.org request failed: unexpected error for {path}: {type(error).__name__}: {error}")
        return None


CLUB_SUFFIX_WORDS=re.compile(r"\b(fc|cf|afc|sc|ac|ssc|ud|cd|rc|bk|if|bv|calcio|club)\b")

def normalize_club_name(name: str) -> str:
    n=CLUB_SUFFIX_WORDS.sub(" ",name.lower())
    return re.sub(r"[^a-z0-9]+"," ",n).strip()


def build_full_team_roster() -> tuple[list[dict[str,Any]],dict[str,str]]:
    # Fetch every club in the 5 big leagues from football-data.org and merge with the
    # hand-curated priority clubs above -- their ids/aliases/journalist coverage are
    # kept exactly as written, this only adds the ~89 non-priority clubs on top. No key
    # -> the curated list is returned unchanged (this is what ran before this feature
    # existed). Auto-generated aliases deliberately skip TLA codes (e.g. "ARS") -- a
    # bare 3-letter substring match against raw article text is too likely to false-hit
    # on unrelated words; full name + short name is the same shape the curated entries
    # already use.
    #
    # Dedup against the curated priority clubs by *normalized* name/alias, not exact
    # string equality -- football-data.org's official names ("Arsenal FC", "Real Madrid
    # CF", "FC Bayern München") routinely don't match our curated bare names ("Arsenal",
    # "Real Madrid", "Bayern Munich") verbatim. Comparing against the full alias set
    # (which already includes variants like "bayern münchen") after stripping club-type
    # suffix words catches these; a first pass here caught all 8 Premier League priority
    # clubs slipping through as false "new" teams under exact-match comparison.
    if not FOOTBALL_DATA_API_KEY: return list(TEAMS),{}
    existing_norms={normalize_club_name(a) for t in TEAMS if t["kind"]=="club" for a in (t["aliases"]+[t["name"],t["short"]])}
    existing_norms.discard("")
    extra_teams=[];extra_domains={};seen_ids=set()
    for index,league in enumerate(LEAGUES):
        if index>0: time.sleep(7)  # shares football-data.org's 10 req/min budget with fetch_stats
        data=call_football_data(f"competitions/{league['code']}/teams")
        if not data:
            print(f"Skipping {league['name']} team roster -- fetch failed, see log above.")
            continue
        for team in data.get("teams",[]):
            name=team.get("name","")
            if not name: continue
            short=team.get("shortName") or name
            if normalize_club_name(name) in existing_norms or normalize_club_name(short) in existing_norms:
                continue  # already covered by a curated priority club
            slug=re.sub(r"[^a-z0-9]+","-",name.lower()).strip("-")
            team_id=f"club-{slug}"
            if team_id in seen_ids: continue
            seen_ids.add(team_id)
            aliases=sorted({a.lower() for a in (name,short) if a})
            extra_teams.append({"id":team_id,"name":name,"short":short,"kind":"club","aliases":aliases,"league":league["code"]})
            domain=domain_of(team.get("website") or "")
            if domain and domain not in OFFICIAL_DOMAINS: extra_domains[domain]=name
    return list(TEAMS)+extra_teams,extra_domains


def fetch_stats() -> dict[str,Any]:
    if not FOOTBALL_DATA_API_KEY:
        return {"generatedAt":None,"leagues":[],"methodology":{"message":"Set FOOTBALL_DATA_API_KEY to enable standings/form."}}
    leagues=[]
    for index,league in enumerate(LEAGUES):
        if index>0: time.sleep(7)  # free tier allows 10 req/min -- stay comfortably under it
        data=call_football_data(f"competitions/{league['code']}/standings")
        if not data:
            print(f"Skipping {league['name']} standings -- fetch failed, see log above.")
            continue
        groups=data.get("standings",[])
        total=next((g for g in groups if g.get("type")=="TOTAL"),groups[0] if groups else None)
        table=[]
        for row in (total.get("table",[]) if total else []):
            team=row.get("team",{})
            table.append({
                "position":row.get("position"),"teamId":team.get("id"),"teamName":team.get("name"),
                "shortName":team.get("shortName"),"tla":team.get("tla"),"crest":team.get("crest"),
                "playedGames":row.get("playedGames"),"won":row.get("won"),"draw":row.get("draw"),
                "lost":row.get("lost"),"points":row.get("points"),"goalsFor":row.get("goalsFor"),
                "goalsAgainst":row.get("goalsAgainst"),"goalDifference":row.get("goalDifference"),
                "form":row.get("form"),
            })
        leagues.append({"code":league["code"],"name":league["name"],"country":league["country"],"standings":table})
    return {"generatedAt":dt.datetime.now(dt.timezone.utc).isoformat(),"leagues":leagues,"methodology":{"message":"Standings and recent form from football-data.org (free tier).","source":"football-data.org"}}


def main() -> None:
    if FOOTBALL_DATA_API_KEY:
        full_roster,extra_domains=build_full_team_roster()
        added=len(full_roster)-len(TEAMS)
        TEAMS[:]=full_roster
        OFFICIAL_DOMAINS.update(extra_domains)
        print(f"Team roster: {len(TEAMS)} total ({added} auto-fetched, {len(extra_domains)} new official domains)")
        time.sleep(7)  # clear the 10 req/min budget before fetch_stats' own calls below

    articles=collect_articles();summarize_articles(articles)
    payload={"generatedAt":dt.datetime.now(dt.timezone.utc).isoformat(),"articleCount":len(articles),"articles":articles,"sources":source_catalog(),"journalists":JOURNALISTS,"teams":TEAMS,"methodology":{"summary":"Titles and feed excerpts only. Full articles are never copied.","aiModel":None,"translationStatus":"No AI translation provider is configured yet -- summaryTh is a placeholder, not a translation."}}
    OUTPUT.parent.mkdir(parents=True,exist_ok=True);OUTPUT.write_text(json.dumps(payload,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf-8");print(f"Wrote {len(articles)} articles to {OUTPUT}")

    stats=fetch_stats()
    STATS_OUTPUT.parent.mkdir(parents=True,exist_ok=True);STATS_OUTPUT.write_text(json.dumps(stats,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf-8")
    print(f"Wrote {len(stats.get('leagues',[]))} leagues to {STATS_OUTPUT}")

if __name__=="__main__": main()
