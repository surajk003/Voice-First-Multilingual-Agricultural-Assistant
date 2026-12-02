"""Download the real public source documents listed in data/sources.json into data/raw/ (not committed).

    python scripts/fetch_data.py            # download everything reachable
Then:  python scripts/build_kb.py           # parse -> chunk -> data/kb/*.md with metadata + approval status
"""
import json
import sys
import time
from pathlib import Path
from urllib.parse import quote, urlsplit, urlunsplit

import httpx

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"


def enc(url: str) -> str:
    p = urlsplit(url)
    return urlunsplit((p.scheme, p.netloc, quote(p.path, safe="/%()"), p.query, ""))


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    srcs = json.loads((ROOT / "data" / "sources.json").read_text(encoding="utf-8"))
    for s in srcs:
        dst = RAW / s["file"]
        if dst.exists() and dst.stat().st_size > 1000:
            s["downloaded"] = True
            continue
        try:
            r = httpx.get(enc(s["url"]), headers={"User-Agent": "Mozilla/5.0"}, timeout=60, follow_redirects=True)
            r.raise_for_status()
            if b"%PDF" not in r.content[:1024]:
                raise ValueError("not a PDF")
            dst.write_bytes(r.content)
            s["downloaded"] = True
            s["date_accessed"] = time.strftime("%Y-%m-%d")
            print("ok  ", s["file"], len(r.content))
        except Exception as e:  # noqa: BLE001
            s["downloaded"] = False
            print("FAIL", s["file"], type(e).__name__, str(e)[:80], file=sys.stderr)
    (ROOT / "data" / "sources.json").write_text(json.dumps(srcs, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
