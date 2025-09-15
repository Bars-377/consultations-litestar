import os
import json
import threading
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, asdict

from litestar import Litestar, get, post, Request, Response

DATA_FILE = "texts.json"
HTML_FILE = "index.html"


@dataclass
class TextBlock:
    id: int
    title: str = ""
    text: str = ""
    format: str = "plain"

    @classmethod
    def from_dict(cls, obj: Dict[str, Any]) -> "TextBlock":
        return cls(
            id=int(obj.get("id", 0)),
            title=str(obj.get("title", "")),
            text=str(obj.get("text", "")),
            format=str(obj.get("format", "plain")),
        )


class TextStorage:
    def __init__(self, filename: str):
        self.filename = filename
        self.lock = threading.Lock()
        self._ensure_file()

    def _ensure_file(self) -> None:
        if not os.path.exists(self.filename):
            with self.lock:
                if not os.path.exists(self.filename):
                    with open(self.filename, "w", encoding="utf-8") as f:
                        json.dump([], f, ensure_ascii=False, indent=2)

    def load(self) -> List[TextBlock]:
        with self.lock, open(self.filename, "r", encoding="utf-8") as f:
            return [TextBlock.from_dict(obj) for obj in json.load(f)]

    def save(self, data: List[TextBlock]) -> None:
        tmp = self.filename + ".tmp"
        with self.lock, open(tmp, "w", encoding="utf-8") as f:
            json.dump([asdict(d) for d in data], f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.filename)


storage = TextStorage(DATA_FILE)


@get("/api/texts", sync_to_thread=False)
def get_or_search_texts(id: Optional[int] = None, title: Optional[str] = None) -> Response:
    all_texts = storage.load()
    results = all_texts

    if id is not None:
        results = [t for t in results if t.id == id]

    if title is not None:
        results = [t for t in results if title.lower() in t.title.lower()]

    return Response([asdict(t) for t in results], media_type="application/json")


@post("/api/texts")
async def post_texts(request: Request) -> Response:
    try:
        raw_data = await request.json()
    except Exception:
        return Response({"error": "Invalid JSON"}, status_code=400)

    if not isinstance(raw_data, list):
        return Response({"error": "Expected array"}, status_code=400)

    try:
        data = [TextBlock.from_dict(obj) for obj in raw_data]
    except Exception as e:
        return Response({"error": f"Invalid structure: {e}"}, status_code=400)

    storage.save(data)
    return Response({"ok": True, "count": len(data)}, media_type="application/json")


@get("/", sync_to_thread=False)
def index() -> Response:
    if not os.path.exists(HTML_FILE):
        raise FileNotFoundError(f"{HTML_FILE} не найден. Поместите index.html рядом с app.py")
    with open(HTML_FILE, "r", encoding="utf-8") as f:
        html = f.read()
    return Response(html, media_type="text/html; charset=utf-8")


app = Litestar(route_handlers=[index, get_or_search_texts, post_texts])


if __name__ == "__main__":
    storage._ensure_file()
    app.run(host="0.0.0.0", port=8000)