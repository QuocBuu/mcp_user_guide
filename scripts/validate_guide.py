"""Check local navigation, image references, accessibility labels and animated assets."""
from __future__ import annotations

import json
import subprocess
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parent.parent


class GuideParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.ids: set[str] = set()
        self.references: list[str] = []
        self.errors: list[str] = []
        self.images = 0
        self.code_language: str | None = None
        self.code_parts: list[str] = []
        self.in_code = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "pre":
            self.code_language = attributes.get("data-lang")
            self.code_parts = []
        if tag == "code" and self.code_language is not None:
            self.in_code = True
        element_id = attributes.get("id")
        if element_id:
            if element_id in self.ids:
                self.errors.append(f"Duplicate id: {element_id}")
            self.ids.add(element_id)
        if tag == "img":
            self.images += 1
            if not attributes.get("alt"):
                self.errors.append("Image is missing alternative text")
        for name in ("href", "src", "srcset"):
            value = attributes.get(name)
            if value:
                self.references.append(value)

    def handle_data(self, data: str) -> None:
        if self.in_code:
            self.code_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "code" and self.in_code:
            self.in_code = False
        if tag != "pre" or self.code_language is None:
            return
        source = "".join(self.code_parts)
        if self.code_language == "bash":
            result = subprocess.run(["bash", "-n"], input=source, capture_output=True, text=True, check=False)
            if result.returncode:
                self.errors.append(f"Invalid Bash example: {result.stderr.strip()}")
        elif self.code_language == "json":
            try:
                json.loads(source)
            except json.JSONDecodeError as exc:
                self.errors.append(f"Invalid JSON example: {exc}")
        self.code_language = None

    def check_references(self) -> None:
        for reference in self.references:
            parsed = urlsplit(reference)
            if parsed.scheme or parsed.netloc:
                continue
            if parsed.fragment and not parsed.path and parsed.fragment not in self.ids:
                self.errors.append(f"Missing section: #{parsed.fragment}")
            if parsed.path and not (ROOT / unquote(parsed.path)).is_file():
                self.errors.append(f"Missing local file: {parsed.path}")


def main() -> None:
    parser = GuideParser()
    parser.feed((ROOT / "index.html").read_text(encoding="utf-8"))
    parser.check_references()
    for image in (ROOT / "images").glob("*.gif"):
        if image.read_bytes()[:6] not in (b"GIF87a", b"GIF89a"):
            parser.errors.append(f"Invalid GIF signature: {image.name}")
    if parser.images < 7:
        parser.errors.append(f"Expected at least seven illustrations, found {parser.images}")
    if parser.errors:
        raise SystemExit("\n".join(parser.errors))
    print(f"Guide OK: {len(parser.ids)} section IDs, {parser.images} illustrations, local links resolved")


if __name__ == "__main__":
    main()
