valores_sync.py
import re
from typing import Dict, Any, Optional
import aiohttp

WIKI_API = "https://blox-fruits.fandom.com/api.php"

ALIASES: Dict[str, str] = {
    "leopard": "tiger",
    "leopardo": "tiger",
    "leo": "tiger",
    "buddha": "buddha",
    "dough": "dough",
    "dragon": "dragon",
    "kitsune": "kitsune",
    "venom": "venom",
    "portal": "portal",
    "mammoth": "mammoth",
    "t-rex": "t-rex",
    "trex": "t-rex",
}


def normalize_item_name(raw_name: str) -> str:
    cleaned = re.sub(r"\s+", " ", (raw_name or "").strip().lower())
    return ALIASES.get(cleaned, cleaned)


async def fetch_wiki_summary(item_name: str, timeout_sec: int = 12) -> Optional[Dict[str, Any]]:
    normalized = normalize_item_name(item_name)
    if not normalized:
        return None

    title = normalized.replace("-", " ").title()
    params = {
        "action": "query",
        "format": "json",
        "prop": "extracts",
        "exintro": "1",
        "explaintext": "1",
        "titles": title,
        "redirects": "1",
    }
    headers = {"User-Agent": "BXF-IA-CleanBot/1.0 (Railway Worker)"}

    try:
        async with aiohttp.ClientSession(headers=headers) as session:
            async with session.get(WIKI_API, params=params, timeout=timeout_sec) as resp:
                if resp.status != 200:
                    return None
                data = await resp.json()
    except Exception:
        return None

    pages = data.get("query", {}).get("pages", {})
    for page_id, page in pages.items():
        if str(page_id) == "-1":
            continue
        extract = (page.get("extract") or "").strip()
        if extract:
            return {
                "item": normalized,
                "title": page.get("title", title),
                "extract": extract[:900],
            }
    return None
fetch_how_to_get(item_name)
