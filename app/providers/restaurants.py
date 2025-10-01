from __future__ import annotations

import datetime as dt
import os
from typing import Any, Dict, List, Optional

import requests


def discover_miami_restaurants(limit: int = 3) -> List[Dict[str, str]]:
    """Discover a few restaurants in Miami using Yelp Fusion if configured.

    Falls back to a static suggestion list if no API key is set or the call fails.
    """
    yelp_key = os.getenv("YELP_API_KEY")
    if yelp_key:
        try:
            headers = {"Authorization": f"Bearer {yelp_key}"}
            params = {
                "term": "restaurants",
                "location": "Miami, FL",
                "sort_by": "rating",
                "limit": str(limit),
                "open_now": "true",
            }
            r = requests.get("https://api.yelp.com/v3/businesses/search", headers=headers, params=params, timeout=8)
            if r.status_code < 400:
                data = r.json()
                items = []
                for b in data.get("businesses", [])[:limit]:
                    items.append({
                        "name": b.get("name", "(Unnamed)"),
                        "url": b.get("url"),
                        "note": f"Rating {b.get('rating', '?')} · {b.get('price', '')} · {b.get('categories')[0]['title'] if b.get('categories') else ''}",
                    })
                if items:
                    return items
        except Exception:
            pass

    # Fallback suggestions (static, minimal)
    return [
        {"name": "Boia De", "url": "https://boiaderestaurant.com/", "note": "Contemporary Italian-American"},
        {"name": "Itamae", "url": "https://www.itamaemiami.com/", "note": "Nikkei-inspired"},
        {"name": "L’Atelier de Joël Robuchon", "url": "https://latelier-miami.com/", "note": "French fine dining"},
    ][:limit]

