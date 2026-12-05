from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
import re
from urllib.parse import quote, urlparse
import urllib.request
import xml.etree.ElementTree as ET

import pandas as pd
from textblob import TextBlob
import yfinance as yf

from fetch import classify_provider_error

# Shared sentiment classification thresholds
POSITIVE_THRESHOLD = 0.1
NEGATIVE_THRESHOLD = -0.1

_STOPWORDS = {
    "about", "after", "against", "amid", "among", "and", "are", "around", "before",
    "being", "between", "billion", "company", "corp", "corporation", "could", "daily",
    "does", "during", "each", "early", "first", "from", "group", "have", "here",
    "holdings", "inc", "india", "indian", "into", "just", "last", "latest", "limited",
    "ltd", "market", "markets", "million", "more", "most", "near", "news", "next",
    "over", "percent", "price", "prices", "quarter", "report", "reported", "reports",
    "says", "share", "shares", "should", "since", "some", "stock", "stocks", "such",
    "than", "that", "their", "them", "then", "there", "these", "they", "this",
    "through", "today", "trading", "under", "update", "using", "week", "were",
    "what", "when", "where", "which", "while", "will", "with", "would", "year", "years",
}


def classify_polarity(polarity: float) -> str:
    """Classifies a polarity score into 'Positive', 'Negative', or 'Neutral'

    using standard shared thresholds.
    """
    if polarity > POSITIVE_THRESHOLD:
        return "Positive"
    elif polarity < NEGATIVE_THRESHOLD:
        return "Negative"
    return "Neutral"


def explain_sentiment_score(polarity: float, sentiment_label: str) -> str:
    """Returns a beginner-friendly explanation of a TextBlob headline sentiment score."""
    if sentiment_label == "Positive":
        return (
            f"The headline wording leans positive (score {polarity:+.2f} > {POSITIVE_THRESHOLD:+.1f}). "
            "Note: This measures word tone only, not whether the claim is verified."
        )
    if sentiment_label == "Negative":
        return (
            f"The headline wording leans negative (score {polarity:+.2f} < {NEGATIVE_THRESHOLD:+.1f}). "
            "Note: This measures word tone only, not whether the claim is verified."
        )
    return (
        f"The headline wording is balanced or factual (score {polarity:+.2f}, within "
        f"{NEGATIVE_THRESHOLD:+.1f} to {POSITIVE_THRESHOLD:+.1f})."
    )


def get_sentiment(ticker: str, raise_errors: bool = False) -> pd.DataFrame:
    """Fetches latest news headlines for a ticker from Yahoo Finance

    and computes sentiment polarity and subjectivity using TextBlob.

    Parameters:
        ticker: Stock ticker symbol.
        raise_errors: When True, provider/network errors raise DataProviderError
                      instead of returning an empty DataFrame.

    Returns:
        DataFrame with columns: Headline, polarity, subjectivity, Sentiment.
        Returns an empty DataFrame if no news is available (or on error when raise_errors=False).
    """
    if not ticker or not isinstance(ticker, str) or not ticker.strip():
        return pd.DataFrame()

    try:
        stock = yf.Ticker(ticker.strip().upper())
        news = getattr(stock, "news", None)
    except Exception as exc:
        if raise_errors:
            raise classify_provider_error(exc) from exc
        # Fallback gracefully on network or unexpected Yahoo Finance issues
        return pd.DataFrame()

    if not news or not isinstance(news, list):
        return pd.DataFrame()

    results = []
    for article in news:
        if not isinstance(article, dict):
            continue

        # Yahoo Finance news structure has evolved across versions:
        # 1. Old structure: article.get('title')
        # 2. Newer structure: article.get('content', {}).get('title')
        title = ""
        content = article.get("content")
        if isinstance(content, dict):
            title = content.get("title", "")
        if not title:
            title = article.get("title", "")

        if not isinstance(title, str) or not title.strip():
            continue

        clean_title = title.strip()
        try:
            blob = TextBlob(clean_title)
            polarity = blob.sentiment.polarity
            subjectivity = blob.sentiment.subjectivity
        except Exception:
            polarity = 0.0
            subjectivity = 0.0

        label = classify_polarity(polarity)
        results.append(
            {
                "Headline": clean_title,
                "polarity": round(float(polarity), 3),
                "subjectivity": round(float(subjectivity), 3),
                "Sentiment": label,
            }
        )

    return pd.DataFrame(results)


def get_sentiment_summary(df: pd.DataFrame):
    """Calculates overall sentiment summary string and average polarity.

    Returns:
        tuple (summary_text, avg_polarity)
        Returns ("No data", None) if dataframe is empty.
    """
    if df is None or not isinstance(df, pd.DataFrame) or df.empty:
        return "No data", None

    if "polarity" not in df.columns or "Sentiment" not in df.columns:
        return "No data", None

    avg_polarity = float(df["polarity"].mean())
    overall_sentiment = classify_polarity(avg_polarity)

    counts = df["Sentiment"].value_counts()
    pos = int(counts.get("Positive", 0))
    neg = int(counts.get("Negative", 0))
    neu = int(counts.get("Neutral", 0))

    summary = f"{overall_sentiment} | {pos} positive, {neg} negative, {neu} neutral"
    return summary, round(avg_polarity, 3)


def _extract_domain(url: str | None) -> str:
    """Extracts a clean lowercase root-like domain without leading 'www.'."""
    if not url or not isinstance(url, str):
        return ""
    try:
        netloc = urlparse(url.strip()).netloc.lower()
        if netloc.startswith("www."):
            netloc = netloc[4:]
        return netloc
    except Exception:
        return ""


def _domains_match(domain_a: str, domain_b: str) -> bool:
    """Checks if two domains refer to the same organization domain or subdomain."""
    if not domain_a or not domain_b:
        return False
    return (
        domain_a == domain_b
        or domain_a.endswith("." + domain_b)
        or domain_b.endswith("." + domain_a)
    )


def _normalize_headline(title: str) -> str:
    """Normalizes headline text for duplicate/syndication detection."""
    cleaned = re.sub(r"[^a-z0-9\s]", " ", title.lower())
    return " ".join(cleaned.split())


def _strip_rss_publisher_suffix(title: str, publisher: str) -> str:
    """Google News RSS often appends ' - Publisher' at the end of titles."""
    if publisher and title.endswith(f" - {publisher}"):
        return title[: -len(f" - {publisher}")].strip()
    if " - " in title:
        parts = title.rsplit(" - ", 1)
        if len(parts[1]) <= 40:
            return parts[0].strip()
    return title.strip()


def _parse_yahoo_article(article: dict) -> dict | None:
    """Extracts standardized metadata from Yahoo Finance Search or Ticker news dicts."""
    if not isinstance(article, dict):
        return None

    content = article.get("content") if isinstance(article.get("content"), dict) else {}
    title = (content.get("title") or article.get("title") or "").strip()
    if not title:
        return None

    publisher = ""
    if isinstance(content.get("provider"), dict):
        publisher = (content["provider"].get("displayName") or "").strip()
    if not publisher:
        publisher = (article.get("publisher") or "").strip() or "Yahoo Finance"

    link = ""
    if isinstance(content.get("canonicalUrl"), dict):
        link = (content["canonicalUrl"].get("url") or "").strip()
    if not link and isinstance(content.get("clickThroughUrl"), dict):
        link = (content["clickThroughUrl"].get("url") or "").strip()
    if not link:
        link = (article.get("link") or "").strip()

    pub_dt = None
    pub_date_str = content.get("pubDate") or article.get("pubDate")
    if isinstance(pub_date_str, str) and pub_date_str.strip():
        try:
            pub_dt = datetime.fromisoformat(pub_date_str.replace("Z", "+00:00"))
        except ValueError:
            pub_dt = None
    if pub_dt is None and article.get("providerPublishTime"):
        try:
            pub_dt = datetime.fromtimestamp(int(article["providerPublishTime"]), tz=timezone.utc)
        except (TypeError, ValueError, OSError):
            pub_dt = None

    return {
        "Headline": title,
        "Publisher": publisher,
        "PublisherDomain": _extract_domain(link),
        "PublishedDt": pub_dt,
        "Published": pub_dt.strftime("%Y-%m-%d %H:%M UTC") if pub_dt else "Date unavailable",
        "Link": link,
        "SourceFeed": "Yahoo Finance",
    }


def _fetch_yahoo_news_items(ticker: str, company_name: str | None = None) -> tuple[list[dict], str | None]:
    """Retrieves Yahoo Finance news via Ticker.news with yf.Search fallback."""
    raw_items: list[dict] = []
    err_msg: str | None = None
    clean_ticker = ticker.strip().upper()

    try:
        stock = yf.Ticker(clean_ticker)
        ticker_news = getattr(stock, "news", None)
        if isinstance(ticker_news, list) and ticker_news:
            raw_items.extend(ticker_news)
    except Exception as exc:
        if "yfdataexception" not in type(exc).__name__.lower():
            err_msg = str(classify_provider_error(exc))

    # Fallback or supplement with yf.Search news if Ticker.news was empty or unavailable
    if not raw_items:
        search_queries = [clean_ticker]
        if company_name and company_name.strip().upper() != clean_ticker:
            search_queries.append(company_name.strip())
        for query in search_queries:
            try:
                search_obj = yf.Search(query, max_results=2, news_count=12, timeout=12, raise_errors=True)
                s_news = getattr(search_obj, "news", None) or []
                if isinstance(s_news, list) and s_news:
                    raw_items.extend(s_news)
                    err_msg = None
                    break
            except Exception as exc:
                err_msg = str(classify_provider_error(exc))

    parsed = []
    for item in raw_items:
        row = _parse_yahoo_article(item)
        if row is not None:
            parsed.append(row)
    return parsed, err_msg


def _fetch_google_news_rss(
    query: str, is_indian_market: bool = False, timeout: int = 10
) -> tuple[list[dict], bool]:
    """Fetches public Google News RSS items for independent publisher cross-checking."""
    if not query or not query.strip():
        return [], False

    hl, gl, ceid = ("en-IN", "IN", "IN:en") if is_indian_market else ("en-US", "US", "US:en")
    encoded_q = quote(query.strip())
    url = f"https://news.google.com/rss/search?q={encoded_q}&hl={hl}&gl={gl}&ceid={ceid}"

    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            xml_data = resp.read()
        root = ET.fromstring(xml_data)
    except Exception:
        return [], False

    items = []
    for elem in root.findall("./channel/item")[:20]:
        raw_title = (elem.findtext("title") or "").strip()
        link = (elem.findtext("link") or "").strip()
        src_elem = elem.find("source")
        publisher = (src_elem.text or "").strip() if src_elem is not None else "Independent News"
        src_url = src_elem.attrib.get("url", "") if src_elem is not None else ""
        title = _strip_rss_publisher_suffix(raw_title, publisher)
        if not title:
            continue

        pub_dt = None
        pub_raw = (elem.findtext("pubDate") or "").strip()
        if pub_raw:
            try:
                pub_dt = parsedate_to_datetime(pub_raw)
                if pub_dt.tzinfo is None:
                    pub_dt = pub_dt.replace(tzinfo=timezone.utc)
                else:
                    pub_dt = pub_dt.astimezone(timezone.utc)
            except Exception:
                pub_dt = None

        items.append(
            {
                "Headline": title,
                "Publisher": publisher,
                "PublisherDomain": _extract_domain(src_url) or _extract_domain(link),
                "PublishedDt": pub_dt,
                "Published": pub_dt.strftime("%Y-%m-%d %H:%M UTC") if pub_dt else "Date unavailable",
                "Link": link,
                "SourceFeed": "Google News RSS",
            }
        )
    return items, True


def _extract_event_keywords(text: str, company_tokens: set[str]) -> set[str]:
    """Extracts meaningful non-company keywords for event/claim matching."""
    words = re.findall(r"[a-z0-9]{3,}", text.lower())
    return {w for w in words if w not in _STOPWORDS and w not in company_tokens}


def _deduplicate_articles(articles: list[dict]) -> list[dict]:
    """Removes duplicate URLs and identical/syndicated headlines, preserving newest/best metadata."""
    seen_urls: set[str] = set()
    seen_titles: set[str] = set()
    deduped: list[dict] = []

    # Sort newest first (missing dates placed last)
    sorted_articles = sorted(
        articles,
        key=lambda a: a["PublishedDt"].timestamp() if a.get("PublishedDt") else 0.0,
        reverse=True,
    )

    for art in sorted_articles:
        norm_title = _normalize_headline(art["Headline"])
        norm_url = art.get("Link", "").strip().lower()
        if not norm_title:
            continue
        if norm_url and norm_url in seen_urls:
            continue
        if norm_title in seen_titles:
            continue
        if norm_url:
            seen_urls.add(norm_url)
        seen_titles.add(norm_title)
        deduped.append(art)

    return deduped


def _score_and_verify_articles(
    articles: list[dict],
    ticker: str,
    company_name: str | None = None,
    website: str | None = None,
    sec_filings: list[dict] | None = None,
    corroboration_pool: list[dict] | None = None,
    rss_available: bool = False,
) -> pd.DataFrame:
    """Computes TextBlob sentiment and performs transparent multi-source evidence verification."""
    if not articles:
        return pd.DataFrame()

    official_domain = _extract_domain(website)
    base_ticker = ticker.split(".")[0].lower() if ticker else ""
    company_tokens = {base_ticker} if base_ticker else set()
    if company_name:
        company_tokens.update(re.findall(r"[a-z0-9]{2,}", company_name.lower()))

    # Pre-compute sentiment for primary articles and corroboration pool
    all_pool = _deduplicate_articles(articles + (corroboration_pool or []))

    def _compute_tone(title: str) -> tuple[float, float, str]:
        try:
            blob = TextBlob(title)
            pol = round(float(blob.sentiment.polarity), 3)
            subj = round(float(blob.sentiment.subjectivity), 3)
        except Exception:
            pol, subj = 0.0, 0.0
        return pol, subj, classify_polarity(pol)

    for item in all_pool:
        if "polarity" not in item:
            pol, subj, label = _compute_tone(item["Headline"])
            item["polarity"] = pol
            item["subjectivity"] = subj
            item["Sentiment"] = label
        item["_norm_title"] = _normalize_headline(item["Headline"])
        item["_keywords"] = _extract_event_keywords(item["Headline"], company_tokens)

    rows = []
    for art in articles:
        pol, subj, label = _compute_tone(art["Headline"])
        art["polarity"] = pol
        art["subjectivity"] = subj
        art["Sentiment"] = label
        art_kw = _extract_event_keywords(art["Headline"], company_tokens)
        art_dt = art.get("PublishedDt")
        art_norm_title = _normalize_headline(art["Headline"])

        # 1. Check for official confirmation (official company domain or matching SEC filing)
        official_links: list[tuple[str, str]] = []
        if official_domain and _domains_match(art.get("PublisherDomain", ""), official_domain):
            if art.get("Link"):
                official_links.append((f"Official domain ({official_domain})", art["Link"]))

        if sec_filings and art_dt is not None:
            art_date = art_dt.date()
            for filing in sec_filings:
                f_date = filing.get("date")
                if isinstance(f_date, str):
                    try:
                        f_date = date.fromisoformat(f_date[:10])
                    except ValueError:
                        f_date = None
                f_title = (filing.get("title") or "").strip()
                f_type = (filing.get("type") or "").strip()
                f_url = (filing.get("edgarUrl") or "").strip()
                if not f_date or not f_url:
                    continue
                if abs((art_date - f_date).days) <= 5:
                    f_kw = _extract_event_keywords(f"{f_type} {f_title}", company_tokens)
                    if len(art_kw & f_kw) >= 2:
                        official_links.append((f"SEC {f_type} ({f_date})", f_url))

        # 2. Check for independent corroboration across distinct non-syndicated publishers
        independent_matches: list[dict] = []
        for candidate in all_pool:
            if candidate["_norm_title"] == art_norm_title:
                # Same headline (syndicated copy) -> NOT independent confirmation
                continue
            if candidate["Publisher"].lower() == art["Publisher"].lower():
                continue
            if art_dt is not None and candidate.get("PublishedDt") is not None:
                if abs((art_dt - candidate["PublishedDt"]).days) > 3:
                    continue
            overlap = art_kw & candidate["_keywords"]
            if len(overlap) >= 2:
                independent_matches.append(candidate)

        # Deduplicate independent matches by publisher
        seen_pubs: set[str] = set()
        unique_ind_matches: list[dict] = []
        for match in independent_matches:
            pub_key = match["Publisher"].lower()
            if pub_key not in seen_pubs:
                seen_pubs.add(pub_key)
                unique_ind_matches.append(match)

        # Determine honest evidence status
        supporting_links: list[tuple[str, str]] = []
        if official_links:
            status = "Official confirmation found"
            supporting_links = official_links[:3]
            explanation = (
                "Matched an official company domain item or SEC filing within the event date window."
            )
        elif unique_ind_matches:
            match_sentiments = {m["Sentiment"] for m in unique_ind_matches} | {label}
            if "Positive" in match_sentiments and "Negative" in match_sentiments:
                status = "Conflicting information found"
                explanation = (
                    "Independent sources covering similar event keywords in this period report opposing tones."
                )
            else:
                status = "Supported by multiple independent sources"
                explanation = (
                    f"Corroborated by {len(unique_ind_matches)} other distinct publisher(s) "
                    "on overlapping event terms within ±3 days."
                )
            supporting_links = [
                (f"{m['Publisher']}", m["Link"]) for m in unique_ind_matches[:3] if m.get("Link")
            ]
        elif not rss_available and not sec_filings:
            status = "Unable to verify"
            explanation = (
                "External corroboration feeds or official disclosures were unavailable for this stock."
            )
        elif art_dt is None:
            status = "Unable to verify"
            explanation = "Article publication timestamp is missing, preventing date-matched verification."
        else:
            status = "Reported but not officially confirmed"
            explanation = (
                "Reported by this outlet, but no matching official disclosure or second independent "
                "source was retrieved. Lack of confirmation does not mean the report is false."
            )

        rows.append(
            {
                "Headline": art["Headline"],
                "Publisher": art["Publisher"],
                "Published": art["Published"],
                "Link": art["Link"],
                "SourceFeed": art["SourceFeed"],
                "polarity": pol,
                "subjectivity": subj,
                "Sentiment": label,
                "SentimentExplanation": explain_sentiment_score(pol, label),
                "EvidenceStatus": status,
                "EvidenceExplanation": explanation,
                "SupportingLinks": supporting_links,
            }
        )

    return pd.DataFrame(rows)


def fetch_news_and_verification(
    ticker: str,
    company_name: str | None = None,
    website: str | None = None,
    sec_filings: list[dict] | None = None,
    country: str | None = None,
) -> dict:
    """Fetches deduplicated recent news, TextBlob sentiment, and transparent evidence checks."""
    clean_ticker = ticker.strip().upper() if isinstance(ticker, str) else ""
    if not clean_ticker:
        return {"articles_df": pd.DataFrame(), "error": None, "rss_available": False}

    yahoo_items, yahoo_err = _fetch_yahoo_news_items(clean_ticker, company_name=company_name)

    is_india = clean_ticker.endswith((".NS", ".BO")) or (country or "").lower() == "india"
    rss_query = company_name.strip() if company_name and company_name.strip() != clean_ticker else clean_ticker
    rss_items, rss_available = _fetch_google_news_rss(rss_query, is_indian_market=is_india)

    # Combine primary items (Yahoo first, plus top RSS items if Yahoo returned few/none)
    combined = list(yahoo_items)
    if len(combined) < 5 and rss_items:
        combined.extend(rss_items[:10])

    deduped_primary = _deduplicate_articles(combined)[:15]
    if not deduped_primary:
        return {
            "articles_df": pd.DataFrame(),
            "error": yahoo_err if not rss_available else None,
            "rss_available": rss_available,
        }

    articles_df = _score_and_verify_articles(
        deduped_primary,
        ticker=clean_ticker,
        company_name=company_name,
        website=website,
        sec_filings=sec_filings,
        corroboration_pool=rss_items,
        rss_available=rss_available,
    )

    return {
        "articles_df": articles_df,
        "error": None,
        "rss_available": rss_available,
    }


def fetch_market_news(limit: int = 8) -> list[dict]:
    """Fetches recent genuine market headlines via Yahoo Finance search news with RSS fallback."""
    collected: list[dict] = []
    seen_titles: set[str] = set()

    for query in ("stock market today", "Nifty Sensex market"):
        try:
            search_obj = yf.Search(query, max_results=0, news_count=10)
            raw_news = getattr(search_obj, "news", None) or []
        except Exception:
            raw_news = []
        if not isinstance(raw_news, list):
            continue

        for entry in raw_news:
            parsed = _parse_yahoo_article(entry)
            if not parsed:
                continue
            norm_key = _normalize_headline(parsed["Headline"])
            if not norm_key or norm_key in seen_titles:
                continue
            seen_titles.add(norm_key)
            collected.append(
                {
                    "Headline": parsed["Headline"],
                    "Publisher": parsed["Publisher"],
                    "Published": parsed["Published"],
                    "PublishedDt": parsed["PublishedDt"],
                    "Link": parsed["Link"],
                }
            )

    if not collected:
        rss_items, _ = _fetch_google_news_rss("stock market", is_indian_market=False)
        for item in rss_items:
            norm_key = _normalize_headline(item["Headline"])
            if not norm_key or norm_key in seen_titles:
                continue
            seen_titles.add(norm_key)
            collected.append(
                {
                    "Headline": item["Headline"],
                    "Publisher": item["Publisher"],
                    "Published": item["Published"],
                    "PublishedDt": item["PublishedDt"],
                    "Link": item["Link"],
                }
            )

    collected.sort(
        key=lambda item: item["PublishedDt"] or datetime(1970, 1, 1, tzinfo=timezone.utc),
        reverse=True,
    )
    return collected[:limit]
