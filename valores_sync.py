import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, Optional

from wiki_bf import normalize_item_name

DEFAULT_VALORES_PATH = os.getenv("VALORES_PATH", "valores.json")
VALORES_FUENTE = "bloxfruitsvalues.com"


def _default_payload() -> Dict[str, Any]:
    return {
        "_actualizado": None,
        "_estado_sync": "sin_sincronizar",
        "_fuente": VALORES_FUENTE,
        "items": {},
    }


def load_valores(path: str = DEFAULT_VALORES_PATH) -> Dict[str, Any]:
    file_path = Path(path)
    if not file_path.exists():
        return _default_payload()

    try:
        raw = file_path.read_text(encoding="utf-8")
        data = json.loads(raw)
        if not isinstance(data, dict) or not isinstance(data.get("items"), dict):
            return _default_payload()
        return data
    except Exception:
        return _default_payload()


def save_valores_atomic(data: Dict[str, Any], path: str = DEFAULT_VALORES_PATH) -> None:
    file_path = Path(path)
    file_path.parent.mkdir(parents=True, exist_ok=True)

    payload = {
        "_actualizado": datetime.now(timezone.utc).isoformat(),
        "_estado_sync": data.get("_estado_sync", "ok"),
        "_fuente": VALORES_FUENTE,
        "items": data.get("items", {}),
    }

    fd, tmp_name = tempfile.mkstemp(prefix=".valores_", suffix=".tmp", dir=str(file_path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as tmp_file:
            json.dump(payload, tmp_file, ensure_ascii=False, indent=2)
            tmp_file.flush()
            os.fsync(tmp_file.fileno())
        os.replace(tmp_name, file_path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def set_item_value(
    item_name: str,
    value_text: str,
    demand: Optional[str] = None,
    path: str = DEFAULT_VALORES_PATH,
) -> Dict[str, Any]:
    normalized = normalize_item_name(item_name)
    data = load_valores(path)
    items = data["items"]

    items[normalized] = {
        "valor": value_text.strip(),
        "demanda": (demand or "no_especificada").strip(),
        "fuente": VALORES_FUENTE,
        "actualizado": datetime.now(timezone.utc).isoformat(),
    }
    data["_estado_sync"] = "actualizado_manual"
    save_valores_atomic(data, path)
    return items[normalized]


def get_item_value(item_name: str, path: str = DEFAULT_VALORES_PATH) -> Optional[Dict[str, Any]]:
    normalized = normalize_item_name(item_name)
    data = load_valores(path)
    entry = data.get("items", {}).get(normalized)
    if not isinstance(entry, dict) or not entry.get("valor"):
        return None
    return {"item": normalized, **entry}
