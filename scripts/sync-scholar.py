import html
import json
import os
from pathlib import Path
import re
import unicodedata
from urllib.parse import urlencode
from urllib.request import urlopen

AUTHOR = "9D7bdQ4AAAAJ"


def title_key(title):
    return "".join(c for c in unicodedata.normalize("NFKC", title).casefold() if c.isalnum())


def fetch_articles(key):
    for start in range(0, 1000, 100):
        params = urlencode(dict(engine="google_scholar_author", author_id=AUTHOR,
                                api_key=key, hl="en", start=start, num=100))
        try:
            with urlopen("https://serpapi.com/search.json?" + params, timeout=30) as response:
                page = json.load(response)
        except (OSError, ValueError):
            raise SystemExit("Scholar provider request failed.") from None
        if page.get("error") or not page.get("articles"):
            raise SystemExit("Scholar provider returned no articles or an error.")
        yield from page["articles"]
        if not page.get("serpapi_pagination", {}).get("next"):
            return
    raise SystemExit("Scholar pagination limit reached.")


def render_articles(articles, existing):
    groups = {}
    for article in articles:
        title = article["title"]
        citation = article.get("citation_id", "")
        normalized = title_key(title)
        if normalized in existing or not citation.startswith(AUTHOR + ":"):
            continue
        existing.add(normalized)
        year = str(article.get("year") or "")
        year = year if re.fullmatch(r"[0-9]{4}", year) else "Undated"
        query = urlencode(dict(view_op="view_citation", user=AUTHOR, citation_for_view=citation))
        url = html.escape("https://scholar.google.com/citations?" + query)
        authors = html.escape(article.get("authors") or "")
        venue = html.escape(article.get("publication") or "")
        groups.setdefault(year, []).append(
            f'            <li class="pub" data-filters="{year}">\n'
            f'              <h3 class="pub__title">{html.escape(title)}</h3>\n'
            f'              <p class="pub__authors">{authors}</p>\n'
            f'              <p class="pub__venue">{venue}</p>\n'
            f'              <div class="pub__links"><a href="{url}">Google Scholar</a></div>\n'
            '            </li>\n'
        )
    return "".join(
        f'        <div class="pub-group">\n'
        f'          <h3 class="pub-group__year">{year}</h3>\n'
        '          <ol class="pubs">\n' + "".join(groups[year]) +
        '          </ol>\n        </div>\n'
        for year in sorted(groups, key=lambda value: int(value) if value.isdigit() else 0, reverse=True)
    )


def main():
    key = os.environ.get("SERPAPI_API_KEY")
    if not key:
        print("Configure the SERPAPI_API_KEY Actions secret to enable the sync.")
        return
    path = Path("index.html")
    source = path.read_text(encoding="utf-8")
    start = "        <!-- scholar-sync:start -->\n"
    end = "        <!-- scholar-sync:end -->"
    before, rest = source.split(start)
    _, after = rest.split(end)
    existing = {title_key(html.unescape(title)) for title in
                re.findall(r'<h3 class="pub__title">([^<]+)</h3>', before)}
    existing.add(title_key("EverydayMMQA: A Multilingual and Multimodal Framework for Culturally Grounded Spoken Visual QA"))
    section = render_articles(fetch_articles(key), existing)
    path.write_text(before + start + section + end + after, encoding="utf-8")


if __name__ == "__main__":
    main()
