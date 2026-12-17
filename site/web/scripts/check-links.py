"""Check local paths and fragment links in the built Astro preview."""

import argparse
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.ids = set()
        self.search_base = None
        self.links = set()
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attributes):
        if tag == "pagefind-config":
            self.search_base = dict(attributes).get("base-url")
        for attribute, value in attributes:
            if attribute == "id" and value:
                self.ids.add(value)
            if attribute in {"href", "src"} and value:
                self.links.add(value)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, nargs="?", default=Path("dist"))
    root = parser.parse_args().directory.resolve()
    if not (root / "index.html").is_file():
        parser.exit(2, f"No built Astro preview in {root}\n")

    pages = {path: Page(path) for path in sorted(root.rglob("*.html"))}
    count = 0
    problems = []
    for path, page in pages.items():
        relative = path.relative_to(root).as_posix()
        url = "/sievary/" + relative.removesuffix("index.html")
        if page.search_base != "/sievary/":
            problems.append(f"{relative}: wrong Pagefind result base {page.search_base}")
        for link in sorted(page.links):
            parsed = urlsplit(urljoin(url, link))
            if parsed.scheme or parsed.netloc:
                continue
            count += 1
            if not parsed.path.startswith("/sievary/"):
                problems.append(f"{relative}: outside the project base {link}")
                continue
            destination = (root / unquote(parsed.path).removeprefix("/sievary/")).resolve()
            if destination.is_dir():
                destination /= "index.html"
            if not destination.is_relative_to(root) or not destination.is_file():
                problems.append(f"{relative}: missing {link}")
            elif parsed.fragment and destination in pages and unquote(parsed.fragment) not in pages[destination].ids:
                problems.append(f"{relative}: missing anchor for {link}")
    for problem in problems:
        print(problem)
    print(f"Checked {count} links in {len(pages)} pages. {len(problems)} missing.")
    return int(bool(problems))


if __name__ == "__main__":
    raise SystemExit(main())
