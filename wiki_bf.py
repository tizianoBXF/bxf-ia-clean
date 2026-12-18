import re
from typing import Dict, Any, Optional
from urllib.parse import quote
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


async def fetch_how_to_get(item_name: str, timeout_sec: int = 12) -> Optional[Dict[str, Any]]:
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
            resolved_title = page.get("title", title)
            wiki_url = f"https://blox-fruits.fandom.com/wiki/{quote(resolved_title.replace(' ', '_'))}"
            sentences = re.split(r"(?<=[.!?])\s+", extract)
            obtain_lines = [
                s for s in sentences
                if any(k in s.lower() for k in ("obtain", "drop", "boss", "npc", "quest", "craft", "title", "spawn", "raid", "event"))
            ]
            summary = " ".join(obtain_lines[:3]) if obtain_lines else extract[:700]
            return {
                "item": normalized,
                "title": resolved_title,
                "summary": summary[:850],
                "url": wiki_url,
            }
    return None
