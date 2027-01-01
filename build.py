#!/usr/bin/env python3
"""Turns the files in content/ into the finished website in _site/.

    python build.py            build once
    python build.py --serve    build, open http://localhost:8000, and rebuild
                               whenever you save a file in content/ or theme/

You should not need to edit this file to change what the site says.
Needs Python 3.11+ and one package:  pip install markdown
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import re
import shutil
import sys
import threading
import time
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python < 3.11
    sys.exit("This script needs Python 3.11 or newer (for tomllib).")
try:
    import markdown
except ModuleNotFoundError:
    sys.exit("One package is missing. Install it with:  pip install markdown")

ROOT = Path(__file__).resolve().parent
CONTENT = ROOT / "content"
THEME = ROOT / "theme"
OUT = ROOT / "_site"

PHOTO_TYPES = (".jpg", ".jpeg", ".png", ".webp", ".avif")

ICONS = {
    "email": '<rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="m3.5 7.5 8.5 6 8.5-6"/>',
    "scholar": '<path d="m2 9 10-5 10 5-10 5z"/><path d="M6 11.2V16c0 1.4 2.7 3 6 3s6-1.6 6-3v-4.8"/><path d="M22 9v5.5"/>',
    "linkedin": '<rect x="3" y="3" width="18" height="18" rx="3.5"/><path d="M8 11v6"/><path d="M8 7.6v.1"/><path d="M12 17v-6"/><path d="M12 13.6c0-1.5 1-2.6 2.5-2.6s2.5 1.1 2.5 2.6V17"/>',
    "github": '<path d="m8 7-5 5 5 5"/><path d="m16 7 5 5-5 5"/><path d="m13.5 5-3 14"/>',
    "pdf": '<path d="M12 4v11"/><path d="m7.5 11 4.5 4.5 4.5-4.5"/><path d="M5 20h14"/>',
    "link": '<path d="M10 14a4 4 0 0 0 5.7 0l3.1-3.1a4 4 0 0 0-5.7-5.7l-1 1"/><path d="M14 10a4 4 0 0 0-5.7 0l-3.1 3.1a4 4 0 0 0 5.7 5.7l1-1"/>',
}


def icon(name: str) -> str:
    body = ICONS.get(name, ICONS["link"])
    return (
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" '
        f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{body}</svg>'
    )


def esc(text) -> str:
    return html.escape(str(text), quote=True)


ROW = re.compile(r"<(li|h3|h4)([^>]*)>(.+?) :: ([^<\n]+?)</\1>")
INCLUDE = re.compile(r"(?m)^\{\{include ([\w-]+)\}\}[ \t]*$")


def render_markdown(text: str) -> str:
    out = markdown.markdown(text, extensions=["extra", "smarty", "sane_lists", "toc"])
    # "- something :: 2024" or "### somewhere :: 2021 – 2024" puts the date at the right edge
    return ROW.sub(r'<\1\2 class="row"><span>\3</span><span class="when">\4</span></\1>', out)


def expand_includes(text: str) -> str:
    """A line that says {{include reading}} is replaced by the text of content/reading.md."""
    def swap(match: re.Match) -> str:
        path = CONTENT / f"{match.group(1)}.md"
        if not path.exists():
            sys.exit(f"{{{{include {match.group(1)}}}}} was used, but content/{match.group(1)}.md does not exist.")
        return split_front_matter(path.read_text(encoding="utf-8"))[1]
    return INCLUDE.sub(swap, text)


def split_front_matter(text: str) -> tuple[dict, str]:
    """Optional block at the very top of a .md file:
    ---
    title: something
    date: 2026-12-24
    ---
    """
    meta: dict[str, str] = {}
    text = text.lstrip("\ufeff")
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            for line in text[3:end].strip().splitlines():
                if ":" in line:
                    key, value = line.split(":", 1)
                    meta[key.strip().lower()] = value.strip().strip("\"'")
            text = text[end + 4:].lstrip("\n")
    return meta, text


def read_page(path: Path) -> tuple[dict, str]:
    meta, body = split_front_matter(path.read_text(encoding="utf-8"))
    return meta, render_markdown(expand_includes(body))


def plain(html_text: str, limit: int = 160) -> str:
    text = html.unescape(re.sub(r"<[^>]+>", " ", html_text))
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= limit else text[: limit - 1].rsplit(" ", 1)[0] + "…"


def page_file(page: str, home: str) -> str:
    return "index.html" if page == home else f"{page}.html"


def fix_asset_paths(html_text: str, root: str) -> str:
    """Lets pages one folder down (writing posts) use images/... and files/... too."""
    if not root:
        return html_text
    return re.sub(r'((?:src|href)=")((?:images|files)/)', rf"\1{root}\2", html_text)


# ----------------------------------------------------------------------------
# pieces of pages
# ----------------------------------------------------------------------------

def email_parts(site: dict) -> tuple[str, str, str]:
    user, domain = site.get("email_user", ""), site.get("email_domain", "")
    text = f"{user} at {domain}" if user and domain else ""
    return user, domain, text


def home_buttons(site: dict) -> str:
    user, domain, text = email_parts(site)
    email_button = (
        f'<li><button class="btn" type="button" data-u="{esc(user)}" data-d="{esc(domain)}" '
        f'title="write me an email">{icon("email")}{esc(text)}</button></li>'
    ) if text else ""
    items, email_placed = [], False
    for link in site.get("links", []):
        url, label = link.get("url", "").strip(), link.get("label", "link")
        kind = link.get("icon", label.split()[-1].lower())
        if kind == "email":  # a block with icon = "email" marks where the email button goes
            if email_button:
                items.append(email_button)
            email_placed = True
        elif url:
            items.append(
                f'<li><a class="btn" href="{esc(url)}" rel="me noopener">{icon(kind)}{esc(label)}</a></li>'
            )
    if email_button and not email_placed:
        items.append(email_button)
    return '<ul class="buttons">\n      ' + "\n      ".join(items) + "\n    </ul>" if items else ""


def find_photo() -> Path | None:
    folder = CONTENT / "images"
    for ext in PHOTO_TYPES:
        for candidate in (folder / f"profile{ext}", folder / f"profile{ext.upper()}"):
            if candidate.exists():
                return candidate
    return None


def build_home(site: dict) -> str:
    _, blurb = read_page(CONTENT / "home.md")
    photo = find_photo()
    photo_src = f"images/{photo.name}" if photo else "assets/placeholder-photo.svg"
    lines = "".join(f"<span>{esc(line)}</span>" for line in site.get("tagline", []))
    tagline = f'<p class="tagline">{lines}</p>' if lines else ""
    return f"""<section class="hero">
  <img class="photo" src="{photo_src}" alt="portrait of {esc(site['name'])}" width="400" height="400">
  <div class="intro">
    <h1>{esc(site['name'])}</h1>
    {tagline}
    <div class="prose">
{blurb}
    </div>
    {home_buttons(site)}
  </div>
</section>"""


def highlight_names(authors: str, names: list[str]) -> str:
    out = esc(authors)
    if not names:
        return out
    pattern = "|".join(re.escape(esc(n)) for n in sorted(names, key=len, reverse=True))
    return re.sub(f"({pattern})", r"<strong>\1</strong>", out)


def build_publications(site: dict) -> str:
    data = tomllib.loads((CONTENT / "publications.toml").read_text(encoding="utf-8"))
    names = site.get("my_names_in_author_lists", [site["name"]])
    parts = []
    if data.get("intro"):
        parts.append(render_markdown(data["intro"]))
    papers = data.get("paper", [])
    use_sections = any(paper.get("section") for paper in papers)
    groups: dict[str, list[dict]] = {}
    for paper in papers:  # order within a group = order in the file
        key = paper.get("section", "") if use_sections else str(paper.get("year", ""))
        groups.setdefault(key, []).append(paper)
    order = list(groups) if use_sections else sorted(groups, reverse=True)
    count = 0
    for key in order:
        if key:
            parts.append(f"<h2>{esc(key)}</h2>")
        parts.append('<ul class="pubs">')
        for paper in groups[key]:
            venue = esc(paper.get("venue", ""))
            if venue:
                venue = f"<em>{venue}</em>"
            if use_sections and paper.get("year"):
                venue += (", " if venue else "") + esc(paper["year"])
            if paper.get("note"):
                venue += f' <span class="tag">{esc(paper["note"])}</span>'
            links = "".join(
                f'<li><a class="tag" href="{esc(url)}">{esc(label)}</a></li>'
                for label, url in paper.get("links", {}).items() if url
            )
            bib_panel = ""
            if paper.get("bibtex", "").strip():
                count += 1
                links += (f'<li><button class="tag bib-toggle" type="button" aria-expanded="false" '
                          f'aria-controls="bib-{count}">bib</button></li>')
                bib_panel = (f'<div class="bib" id="bib-{count}" hidden>'
                             '<button class="tag bib-copy" type="button">copy</button>'
                             f'<pre><code>{esc(paper["bibtex"].strip())}</code></pre></div>')
            parts.append(
                '<li class="pub">'
                f'<p class="pub-title">{esc(paper.get("title", "untitled"))}</p>'
                f'<p class="pub-authors">{highlight_names(paper.get("authors", ""), names)}</p>'
                + (f'<p class="pub-venue">{venue}</p>' if venue else "")
                + (f'<p class="pub-venue">{esc(paper["also"])}</p>' if paper.get("also") else "")
                + (f'<ul class="pub-links">{links}</ul>' if links else "")
                + bib_panel
                + "</li>"
            )
        parts.append("</ul>")
    return "\n".join(parts)


def cv_publications(site: dict) -> str:
    """The numbered list shown where a page says {{publications}} (used on the cv page)."""
    data = tomllib.loads((CONTENT / "publications.toml").read_text(encoding="utf-8"))
    names = site.get("my_names_in_author_lists", [site["name"]])
    groups: dict[str, list[dict]] = {}
    for paper in data.get("paper", []):
        groups.setdefault(paper.get("section", ""), []).append(paper)
    parts = []
    for section, papers in groups.items():
        if section:
            parts.append(f'<h3 class="dotted">{esc(section)}</h3>')
        parts.append('<ol class="cv-pubs">')
        for paper in papers:
            journal, _, rest = paper.get("venue", "").partition(", ")
            year = esc(paper.get("year", ""))
            if paper.get("note", "").lower() == "accepted":
                where = f'accepted to the <em>{esc(paper.get("venue", ""))}</em>, {year}'
            else:
                where = ", ".join(x for x in (year, f"<em>{esc(journal)}</em>" if journal else "", esc(rest)) if x)
            also = f'. {esc(paper["also"])}' if paper.get("also") else ""
            parts.append(
                f'<li>{highlight_names(paper.get("authors", ""), names)}, '
                f'&ldquo;{esc(paper.get("title", ""))}&rdquo;, {where}{also}</li>'
            )
        parts.append("</ol>")
    return "\n".join(parts)


def build_videos() -> str:
    """The grid of video thumbnails on the music page, from content/music.toml."""
    data = tomllib.loads((CONTENT / "music.toml").read_text(encoding="utf-8"))
    cards = []
    for video in data.get("video", []):
        found = re.search(r"(?:v=|youtu\.be/|embed/|shorts/)([\w-]{11})", video.get("youtube", ""))
        vid = found.group(1) if found else video.get("youtube", "").strip()
        if not re.fullmatch(r"[\w-]{11}", vid):
            sys.exit(f"content/music.toml: could not find a YouTube video id in '{video.get('youtube')}'")
        length = f'<span class="video-length">{esc(video["length"])}</span>' if video.get("length") else ""
        cards.append(
            f'<li class="video"><a href="https://www.youtube.com/watch?v={vid}">'
            f'<span class="video-thumb"><img src="https://i.ytimg.com/vi/{vid}/hqdefault.jpg" alt="" '
            f'loading="lazy" onerror="this.remove()">{length}</span>'
            f'<span class="video-title">{esc(video.get("title", ""))}</span></a></li>'
        )
    return '<ul class="videos">\n' + "\n".join(cards) + "\n</ul>" if cards else ""


def build_books() -> str:
    """The grid of book covers shown where a page says {{books}}, from content/reading.toml."""
    data = tomllib.loads((CONTENT / "reading.toml").read_text(encoding="utf-8"))
    cards = []
    for book in data.get("book", []):
        cover = book.get("cover", "").strip()
        if not cover and book.get("isbn"):
            isbn = re.sub(r"[^0-9Xx]", "", str(book["isbn"]))
            cover = f"https://covers.openlibrary.org/b/isbn/{isbn}-L.jpg"
        image = (f'<img src="{esc(cover)}" alt="cover of {esc(book.get("title", ""))}" loading="lazy" '
                 'onerror="this.remove()">') if cover else ""
        author = f'<span class="book-author">{esc(book["author"])}</span>' if book.get("author") else ""
        cards.append(f'<li class="book"><span class="book-cover">{image}</span>'
                     f'<span class="book-title">{esc(book.get("title", ""))}</span>{author}</li>')
    return '<ul class="books">\n' + "\n".join(cards) + "\n</ul>" if cards else ""


def load_posts() -> list[dict]:
    posts = []
    folder = CONTENT / "writing"
    for path in sorted(folder.glob("*.md")) if folder.is_dir() else []:
        meta, body = read_page(path)
        if meta.get("draft", "").lower() in ("true", "yes"):
            continue
        try:
            date = dt.date.fromisoformat(meta["date"]) if meta.get("date") else None
        except ValueError:
            sys.exit(f"{path.relative_to(ROOT)}: the date should look like 2026-12-24")
        posts.append({
            "slug": path.stem,
            "title": meta.get("title", path.stem.replace("-", " ")),
            "date": date,
            "summary": meta.get("summary", ""),
            "body": body,
        })
    posts.sort(key=lambda p: p["date"] or dt.date.min, reverse=True)
    return posts


def nice_date(date: dt.date | None) -> str:
    return f"{date.day} {date.strftime('%b %Y')}" if date else ""


def post_list(posts: list[dict]) -> str:
    if not posts:
        return ""
    rows = []
    for post in posts:
        summary = f'<p class="post-summary">{esc(post["summary"])}</p>' if post["summary"] else ""
        rows.append(
            f'<li class="post-row"><span class="post-date">{nice_date(post["date"])}</span>'
            f'<div><a href="writing/{post["slug"]}.html">{esc(post["title"])}</a>{summary}</div></li>'
        )
    return '<ul class="posts">\n' + "\n".join(rows) + "\n</ul>"


# ----------------------------------------------------------------------------
# putting it together
# ----------------------------------------------------------------------------

def build() -> None:
    site = tomllib.loads((CONTENT / "site.toml").read_text(encoding="utf-8"))
    template = (THEME / "template.html").read_text(encoding="utf-8")
    pages: list[str] = site["pages"]
    home = pages[0]
    lowercase = site.get("lowercase", True)
    _, _, email_text = email_parts(site)
    default_description = site.get("description") or f"personal website of {site['name']}"

    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "assets").mkdir(parents=True)

    # design files, fonts, your images and files
    for name in ("style.css", "script.js", "placeholder-photo.svg"):
        shutil.copy(THEME / name, OUT / "assets" / name)
    shutil.copytree(THEME / "fonts", OUT / "assets" / "fonts")
    for folder in ("images", "files"):
        if (CONTENT / folder).is_dir():
            shutil.copytree(CONTENT / folder, OUT / folder, ignore=shutil.ignore_patterns(".*", "README.txt"))
    words = site["name"].split()
    initials = (words[0][0] + words[-1][0]) if len(words) > 1 else words[0][0]
    initials = initials.lower() if site.get("lowercase_name", lowercase) else initials.upper()
    (OUT / "assets" / "favicon.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
        '<rect width="64" height="64" rx="24" fill="#8fbaff"/>'
        '<text x="32" y="43" text-anchor="middle" font-family="Arial Narrow, Helvetica, Arial, sans-serif" '
        f'font-weight="700" font-size="30" fill="#000">{esc(initials)}</text></svg>',
        encoding="utf-8",
    )
    (OUT / ".nojekyll").write_text("", encoding="utf-8")

    base_url = site.get("url", "").rstrip("/")
    photo = find_photo()
    built: list[str] = []          # pages to list in sitemap.xml

    def head_extra(out_path: str, is_home: bool) -> str:
        """Extra lines for the page head that help search engines identify the site."""
        lines = []
        if base_url and out_path != "404.html":
            address = base_url + "/" + ("" if out_path == "index.html" else out_path)
            lines.append(f'<link rel="canonical" href="{esc(address)}">')
            lines.append(f'<meta property="og:url" content="{esc(address)}">')
            if photo:
                lines.append(f'<meta property="og:image" content="{esc(base_url)}/images/{esc(photo.name)}">')
        if out_path == "404.html":
            lines.append('<meta name="robots" content="noindex">')
        if is_home and site.get("google_site_verification", "").strip():
            lines.append('<meta name="google-site-verification" '
                         f'content="{esc(site["google_site_verification"].strip())}">')
        if is_home and base_url:
            person = {
                "@context": "https://schema.org",
                "@type": "Person",
                "name": site["name"],
                "url": base_url + "/",
                "sameAs": [link["url"] for link in site.get("links", []) if link.get("url", "").strip()],
            }
            if photo:
                person["image"] = f"{base_url}/images/{photo.name}"
            lines.append('<script type="application/ld+json">'
                         + json.dumps(person, ensure_ascii=False).replace("</", "<\\/") + "</script>")
        return "".join(line + "\n" for line in lines)

    def write(out_path: str, main: str, *, title: str, current: str | None, root: str = "",
              description: str = "", is_home: bool = False) -> None:
        here = ' aria-current="page"'
        nav = "\n".join(
            f'    <a href="{root}{page_file(p, home)}"{here if p == current else ""}>{esc(p)}</a>'
            for p in pages
        )
        values = {
            "page_title": esc(site["name"] if is_home else f"{title} | {site['name']}"),
            "description": esc(description or default_description),
            "root": root,
            "head_extra": head_extra(out_path, is_home),
            "body_class": " ".join(c for c in ("lc" if lowercase else "",
                                               "lc-name" if site.get("lowercase_name", lowercase) else "",
                                               "home" if is_home else "") if c),
            "name": esc(site["name"]),
            "nav": nav,
            "main": fix_asset_paths(main, root),
            "year": str(dt.date.today().year),
            "email_text": esc(email_text),
        }
        page = template
        for key, value in values.items():
            page = page.replace("{{" + key + "}}", value)
        target = OUT / out_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(page, encoding="utf-8")
        if out_path != "404.html":
            built.append(out_path)

    posts = load_posts() if "writing" in pages else []

    for page in pages:
        if page == home:
            main = build_home(site)
            _, blurb = read_page(CONTENT / "home.md")
            write("index.html", main, title=site["name"], current=page, is_home=True,
                  description=site.get("description") or plain(blurb))
            continue

        md_path = CONTENT / f"{page}.md"
        meta, body = read_page(md_path) if md_path.exists() else ({}, "")
        title = meta.get("title", page)
        extra = ""
        actions = ""

        if page == "publications" and (CONTENT / "publications.toml").exists():
            extra = build_publications(site)
        elif page == "writing":
            extra = post_list(posts)
        elif page == "cv":
            pdfs = sorted((CONTENT / "files").glob("cv*.pdf")) if (CONTENT / "files").is_dir() else []
            if pdfs:
                actions = (f'<p class="page-actions"><a class="btn" href="files/{esc(pdfs[0].name)}">'
                           f'{icon("pdf")}download as pdf</a></p>')
        if not md_path.exists() and not extra:
            sys.exit(f"'{page}' is listed under pages in content/site.toml, "
                     f"but content/{page}.md does not exist. Create that file (it can be empty).")

        if "{{publications}}" in body and (CONTENT / "publications.toml").exists():
            body = body.replace("<p>{{publications}}</p>", cv_publications(site))
        if "{{videos}}" in body and (CONTENT / "music.toml").exists():
            body = body.replace("<p>{{videos}}</p>", build_videos())
        if "{{books}}" in body and (CONTENT / "reading.toml").exists():
            body = body.replace("<p>{{books}}</p>", build_books())
        main = (f'<article class="page page-{esc(page)}">\n<h1>{esc(title)}</h1>\n{actions}'
                f'<div class="prose">\n{body}\n{extra}\n</div>\n</article>')
        write(f"{page}.html", main, title=title, current=page, description=meta.get("description", ""))

    for post in posts:
        date_line = f'<p class="page-meta post-date">{nice_date(post["date"])}</p>' if post["date"] else ""
        main = (f'<article class="page">\n<h1>{esc(post["title"])}</h1>\n{date_line}'
                f'<div class="prose">\n{post["body"]}\n</div>\n'
                f'<a class="back" href="../writing.html">back to writing</a>\n</article>')
        write(f"writing/{post['slug']}.html", main, title=post["title"], current="writing", root="../",
              description=post["summary"] or plain(post["body"]))

    write("404.html",
          '<article class="page">\n<h1>page not found</h1>\n<div class="prose">'
          '<p>There is nothing at this address. <a href="/">Back to the home page.</a></p></div>\n</article>',
          title="page not found", current=None, root="/")

    if base_url:
        today = dt.date.today().isoformat()
        entries = "".join(
            f"  <url><loc>{esc(base_url)}/{'' if path == 'index.html' else esc(path)}</loc>"
            f"<lastmod>{today}</lastmod></url>\n" for path in built
        )
        (OUT / "sitemap.xml").write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + entries + "</urlset>\n",
            encoding="utf-8",
        )
        (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {base_url}/sitemap.xml\n",
                                        encoding="utf-8")

    report(site, len(posts))


def report(site: dict, n_posts: int) -> None:
    posts_note = f" and {n_posts} writing post(s)" if n_posts else ""
    print(f"built {len(site['pages'])} pages{posts_note} into _site/")
    todo = []
    for path in sorted(CONTENT.rglob("*")):
        if path.suffix in (".md", ".toml") and "TODO" in path.read_text(encoding="utf-8"):
            todo.append(f"{path.relative_to(ROOT)} still has placeholder text (search it for TODO)")
    if not find_photo():
        todo.append("no photo yet: save yours as content/images/profile.jpg")
    for link in site.get("links", []):
        if not link.get("url", "").strip() and link.get("icon") != "email":
            todo.append(f"content/site.toml: the '{link.get('label')}' link has no url, so its button is hidden")
    if todo:
        print("still to fill in:")
        for item in todo:
            print(f"  - {item}")


# ----------------------------------------------------------------------------
# local preview
# ----------------------------------------------------------------------------

def snapshot() -> dict:
    files = [p for folder in (CONTENT, THEME) for p in folder.rglob("*") if p.is_file()]
    return {p: p.stat().st_mtime for p in files}


def watch() -> None:
    last = snapshot()
    while True:
        time.sleep(1)
        now = snapshot()
        if now != last:
            last = now
            try:
                build()
            except SystemExit as error:
                print(f"\n!! {error}\n")
            except Exception as error:  # keep the preview running on a typo
                print(f"\n!! could not rebuild: {error}\n")


def serve(port: int) -> None:
    import functools
    import http.server
    import webbrowser

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):  # keep the terminal readable
            pass

    handler = functools.partial(Quiet, directory=str(OUT))
    threading.Thread(target=watch, daemon=True).start()
    address = f"http://localhost:{port}"
    print(f"\npreview running at {address}  (ctrl+c to stop; refresh the browser after saving)")
    with http.server.ThreadingHTTPServer(("localhost", port), handler) as server:
        webbrowser.open(address)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nstopped")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--serve", action="store_true", help="preview locally and rebuild on save")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    build()
    if args.serve:
        serve(args.port)
