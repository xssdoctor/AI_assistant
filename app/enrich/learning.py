from __future__ import annotations

import os
import re
import socket
import urllib.parse
from typing import Any, Dict, List, Optional

import requests
from bs4 import BeautifulSoup
from readability import Document
from app.utils.cache import ensure_dir, load_json, save_json, is_fresh


DEFAULT_TIMEOUT = 8


def _fetch_url(url: str, timeout: int = DEFAULT_TIMEOUT) -> Optional[str]:
    try:
        headers = {"User-Agent": "Mozilla/5.0 (GamePlanBot)"}
        r = requests.get(url, headers=headers, timeout=timeout)
        if r.status_code >= 400:
            return None
        content_type = r.headers.get("Content-Type", "")
        if "text/html" not in content_type:
            return None
        return r.text
    except Exception:
        return None


def _summarize_html(html: str) -> Optional[str]:
    try:
        doc = Document(html)
        summary_html = doc.summary(html_partial=True)
        soup = BeautifulSoup(summary_html, "html.parser")
        text = " ".join(soup.get_text(" ").split())
        # Keep a concise snippet
        return text[:600]
    except Exception:
        return None


def _get_latest_newsletters(accounts: List[str], senders: List[str]):
    try:
        from app.providers.gmail import fetch_latest_from_senders  # type: ignore

        return fetch_latest_from_senders(accounts, senders, days=30)
    except Exception:
        return []


def _build_newsletter_catalog(accounts: List[str], senders: List[str], max_messages: int = 100) -> Dict[str, List[Dict[str, str]]]:
    """Build a catalog of links per sender by scanning up to N recent emails.

    Uses cache on disk to avoid repeated scans; cached for 24h by default.
    """
    from app.providers.gmail import fetch_messages_for_sender  # lazy import

    cache_dir = ensure_dir("secrets/cache")
    ttl = int(os.getenv("ENRICHMENT_TTL_HOURS", "24"))
    catalog: Dict[str, List[Dict[str, str]]] = {}
    for sender in senders:
        key = _sanitize_sender(sender)
        path = cache_dir / f"catalog_{key}.json"
        cached = load_json(path)
        if (
            cached
            and is_fresh(cached.get("timestamp", ""), ttl)
            and isinstance(cached.get("links"), list)
        ):
            catalog[sender] = cached["links"]
            continue

        links: List[Dict[str, str]] = []
        try:
            messages = fetch_messages_for_sender(accounts, sender, max_messages=max_messages)
            for msg in messages:
                html = msg.get("html")
                if not html:
                    continue
                extracted = _extract_top_links_from_html(html, limit=5)
                for it in extracted:
                    # Deduplicate by URL
                    if not any(x["url"] == it["url"] for x in links):
                        links.append(it)
        except Exception:
            links = []

        save_json(
            path,
            {
                "timestamp": __import__("datetime").datetime.utcnow().isoformat(),
                "links": links,
            },
        )
        catalog[sender] = links

    return catalog


def get_newsletter_catalog(accounts: List[str], senders: List[str], max_messages: int = 100) -> List[Dict[str, str]]:
    """Return a combined, de-duplicated list of newsletter links across senders.

    Each item: { title, url, sender }
    """
    cats = _build_newsletter_catalog(accounts, senders, max_messages=max_messages)
    combined: List[Dict[str, str]] = []
    seen = set()
    for sender, items in cats.items():
        for it in items or []:
            url = it.get("url")
            if not url or url in seen:
                continue
            seen.add(url)
            combined.append({
                "title": it.get("title") or url,
                "url": url,
                "sender": sender,
            })
    return combined


def _sanitize_sender(sender: str) -> str:
    return sender.replace("@", "_at_").replace("/", "_")


def _extract_top_links_from_html(html: str, limit: int = 3) -> List[Dict[str, str]]:
    soup = BeautifulSoup(html, "html.parser")
    links: List[Dict[str, str]] = []
    seen = set()
    for a in soup.find_all("a"):
        href = a.get("href")
        if not href or not href.startswith("http"):
            continue
        u = urllib.parse.urlparse(href)
        host = u.netloc.lower()
        text = " ".join((a.get_text(" ") or "").split())
        # Heuristics: skip unsubscribe/managers/tracking
        bad = ["unsubscribe", "privacy", "manage", "trk", "utm_", "click.email", "mandrill", "mailchimp"]
        if any(b in href.lower() for b in bad):
            continue
        key = (host, u.path)
        if key in seen:
            continue
        seen.add(key)
        label = text if len(text) >= 4 else (host or href)
        links.append({"title": label, "url": href})
        if len(links) >= limit:
            break
    return links


def build_learning_recommendations(emails: List[Dict[str, Any]], refresh_cache: bool = False) -> Dict[str, Any]:
    """Return a dict with a primary hacking_lesson and an extended learning_queue.

    - Picks first viable link from email list and extracts a short summary
    - Builds a queue of up to 5 links (title or domain as label)
    """
    learning_queue: List[Dict[str, str]] = []
    hacking_lesson: Optional[Dict[str, str]] = None
    newsletter_highlights: List[Dict[str, str]] = []
    newsletter_source: Optional[str] = None

    # First, try newsletters if enabled
    if os.getenv("ENABLE_WEB_ENRICHMENT", "true").lower() in {"true", "1", "yes"}:
        accounts = [a.strip() for a in os.getenv("GMAIL_ACCOUNT_LIST", "").split(",") if a.strip()]
        senders_raw = os.getenv("NEWSLETTER_SENDERS", "drop@disclosed.news,critical-thinking@mail.beehiiv.com")
        senders = [s.strip() for s in senders_raw.split(",") if s.strip()]
        newsletters = _get_latest_newsletters(accounts, senders)
        ttl = int(os.getenv("ENRICHMENT_TTL_HOURS", "24"))
        cache_dir = ensure_dir("secrets/cache")
        import logging
        logger = logging.getLogger("gameplan.enrich")
        for item in newsletters:
            sender = item.get("sender") or "newsletter"
            cache_file = cache_dir / f"news_{_sanitize_sender(sender)}.json"
            cached = load_json(cache_file)
            if (
                not refresh_cache
                and os.getenv("ENABLE_ENRICHMENT_CACHE", "true").lower() in {"true", "1", "yes"}
                and cached
                and cached.get("message_id") == item.get("message_id")
                and is_fresh(cached.get("timestamp", ""), ttl)
            ):
                if not hacking_lesson and cached.get("data", {}).get("hacking_lesson"):
                    hacking_lesson = cached["data"]["hacking_lesson"]
                    newsletter_source = sender
                if cached.get("data", {}).get("newsletter_highlights"):
                    newsletter_highlights = cached["data"]["newsletter_highlights"]
                continue

            # Build from current newsletter
            html = item.get("html")
            snippet = None
            if html:
                snippet = _summarize_html(html)
                if not newsletter_highlights:
                    newsletter_highlights = _extract_top_links_from_html(html, limit=3)
            if not snippet:
                snippet = item.get("snippet")

            if snippet and not hacking_lesson:
                hacking_lesson = {
                    "title": item.get("subject") or f"From {sender}",
                    "url": (item.get("links") or [None])[0],
                    "summary": snippet,
                }
                newsletter_source = sender
                logger.info(
                    "newsletter_selected sender=%s subject=%s message_id=%s",
                    sender,
                    (item.get("subject") or "(no subject)"),
                    item.get("message_id"),
                )

            # Save cache
            save_json(
                cache_file,
                {
                    "message_id": item.get("message_id"),
                    "timestamp": __import__("datetime").datetime.utcnow().isoformat(),
                    "data": {
                        "hacking_lesson": hacking_lesson,
                        "newsletter_highlights": newsletter_highlights,
                    },
                },
            )

    # If no newsletter-derived lesson, try a daily pick from catalog across senders
    if not hacking_lesson and os.getenv("ENABLE_WEB_ENRICHMENT", "true").lower() in {"true", "1", "yes"}:
        accounts = [a.strip() for a in os.getenv("GMAIL_ACCOUNT_LIST", "").split(",") if a.strip()]
        senders_raw = os.getenv("NEWSLETTER_SENDERS", "drop@disclosed.news,critical-thinking@mail.beehiiv.com")
        senders = [s.strip() for s in senders_raw.split(",") if s.strip()]
        max_messages = int(os.getenv("NEWSLETTER_MAX_MESSAGES", "80"))
        catalogs = _build_newsletter_catalog(accounts, senders, max_messages=max_messages)
        # Deterministic daily pick rotating across senders
        from datetime import datetime
        day_index = int(datetime.utcnow().strftime("%j"))  # 1-366
        for i, sender in enumerate(senders):
            links = catalogs.get(sender) or []
            if not links:
                continue
            idx = (day_index + i) % len(links)
            pick = links[idx]
            # Summarize picked link
            html = _fetch_url(pick["url"]) if refresh_cache else None
            snippet = (_summarize_html(html) if html else None) or pick.get("title")
            hacking_lesson = {
                "title": f"From {sender}: {pick.get('title')}",
                "url": pick["url"],
                "summary": snippet,
            }
            newsletter_source = sender
            break

    # Flatten links from emails if still no lesson
    links: List[str] = []
    for m in emails:
        for u in (m.get("links") or [])[:3]:
            if u.startswith("http"):
                links.append(u)

    # Try to fetch/summarize the first link
    for u in links:
        html = _fetch_url(u)
        if not html:
            continue
        snippet = _summarize_html(html)
        if not snippet:
            continue
        hostname = urllib.parse.urlparse(u).netloc
        hacking_lesson = {
            "title": f"Deep dive: {hostname}",
            "url": u,
            "summary": snippet,
        }
        break

    # Build a simple learning queue from the remaining links
    for u in links[:8]:
        parsed = urllib.parse.urlparse(u)
        learning_queue.append({
            "title": parsed.netloc or u,
            "url": u,
        })
        if len(learning_queue) >= 5:
            break

    return {
        "hacking_lesson": hacking_lesson,
        "learning_queue": learning_queue,
        "newsletter_highlights": newsletter_highlights,
        "newsletter_source": newsletter_source,
    }
