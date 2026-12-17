"""Render only the project documents linked from the local preview."""

from collections import Counter
import posixpath
from pathlib import PurePosixPath
import re
from urllib.parse import unquote, urlsplit

from markdown_it import MarkdownIt

from render import h, page, pre, url


MARKDOWN = MarkdownIt("js-default").disable("image")


def local_link(source, href, routes):
    parsed = urlsplit(href)
    if parsed.scheme or parsed.netloc:
        return href if url(href) else None
    dirname = posixpath.dirname(source)
    target = posixpath.normpath(posixpath.join(dirname, unquote(parsed.path))) if parsed.path else source
    if target not in routes:
        return None
    path = posixpath.relpath(routes[target], posixpath.dirname(routes[source])) if parsed.path else ""
    if parsed.fragment:
        path += f"#doc-{parsed.fragment}"
    return path


def markdown_document(content, source, routes):
    tokens = MARKDOWN.parse(content)
    headings = Counter()
    for index, token in enumerate(tokens):
        if token.type == "heading_open":
            heading = "".join(item.content for item in tokens[index + 1].children or [] if item.type in {"text", "code_inline"})
            anchor = re.sub(r"[^\w -]", "", heading.lower()).replace(" ", "-")
            count = headings[anchor]
            headings[anchor] += 1
            token.attrSet("id", "doc-" + anchor + (f"-{count}" if count else ""))
        for inline in token.children or []:
            if inline.type == "link_open":
                href = local_link(source, inline.attrGet("href"), routes)
                if href is None:
                    inline.attrs.pop("href", None)
                else:
                    inline.attrSet("href", href)
    return MARKDOWN.renderer.render(tokens, MARKDOWN.options, {})


def render_document(content, source, title, routes, section):
    route = PurePosixPath(routes[source])
    base = "../" * (len(route.parts) - 1)
    if source.endswith(".md"):
        article = markdown_document(content, source, routes)
    else:
        article = f"<h1>{h(title)}</h1>{pre(content)}"
    label = "Review process" if section == "process" else "Contribute"
    return page(title, f'''<div class="frame section">
      <article class="document source-document">
        <a class="back" href="{base}{section}.html">Back to {label}</a>{article}
      </article></div>''', "", base=base)
