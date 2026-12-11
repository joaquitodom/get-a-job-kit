"""Modo Match: how many of the posting's keywords a CV uses.

  uv run python -m tools.match postulaciones/<archivo>.md [--base cv/master-es.md]

The keywords live inside the tailored CV itself, in an HTML comment the renderer ignores:

  <!-- palabras-clave: control de gestión; Power BI; SAP; forecast -->

Only the visible CV text is counted (comments, including the saved posting, are left out). Matching ignores
case and accents. With --base it also counts the CV the tailored one started from (master or variant), so the
report shows coverage before and after. Prints one line per CV and the keywords still missing.
"""

from __future__ import annotations

import re
import sys
import unicodedata
from pathlib import Path

COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
KEYWORDS_RE = re.compile(r"<!--\s*palabras-clave:(.*?)-->", re.DOTALL | re.IGNORECASE)


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFD", text.lower())
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", text)


def keywords(text: str) -> list[str]:
    """Keywords from the `palabras-clave` comment, in order, without empties or repeats."""
    found = KEYWORDS_RE.search(text)
    if not found:
        return []
    seen: dict[str, str] = {}
    for word in re.split(r"[;\n]", found.group(1)):
        word = word.strip()
        if word and normalize(word) not in seen:
            seen[normalize(word)] = word
    return list(seen.values())


def visible(text: str) -> str:
    return normalize(COMMENT_RE.sub(" ", text))


def coverage(cv_text: str, words: list[str]) -> tuple[int, list[str]]:
    body = visible(cv_text)
    missing = [w for w in words if normalize(w) not in body]
    return len(words) - len(missing), missing


def pct(hit: int, total: int) -> int:
    return round(100 * hit / total) if total else 0


def main(argv: list[str] | None = None) -> int:
    args = list(argv if argv is not None else sys.argv[1:])
    base = None
    if "--base" in args:
        i = args.index("--base")
        if i + 1 >= len(args):
            print(__doc__)
            return 1
        base = Path(args[i + 1])
        del args[i : i + 2]
    if len(args) != 1:
        print(__doc__)
        return 1
    cv = Path(args[0])
    text = cv.read_text(encoding="utf-8")
    words = keywords(text)
    if not words:
        print(f"{cv} no tiene el comentario <!-- palabras-clave: ... -->. Agregalo con las palabras del aviso.")
        return 1
    hit, missing = coverage(text, words)
    line = f"CV a medida: {hit}/{len(words)} ({pct(hit, len(words))}%)"
    if base is not None:
        b_hit, _ = coverage(base.read_text(encoding="utf-8"), words)
        line = f"Base ({base.name}): {b_hit}/{len(words)} ({pct(b_hit, len(words))}%) -> " + line
    print(line)
    print("Faltan: " + (", ".join(missing) if missing else "ninguna"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
