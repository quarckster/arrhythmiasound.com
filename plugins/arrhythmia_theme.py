"""Prepares articles for themes/arrhythmia.

The posts are HTML imported from WordPress. This plugin reads them at build time
and gives every article a `view` with the pieces the theme lays out separately
(label, short title, cover, tracklist, downloads, comments, ...). Files in
content/ are never modified.
"""
import json
import re
from html import escape, unescape
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qs, unquote, urlparse

from bs4 import BeautifulSoup, NavigableString
from pelican import signals

REVIEWS = "review"
PODCASTS = "podcast"
AUDIO_CATEGORIES = (PODCASTS, "podcast/grani-podcast", "podcast/i_like")

# Singular labels for cards and archive rows
LABELS = {
    "news": "Новость", "podcast": "Подкаст", "interview": "Интервью", "misc": "Разное",
    "media": "Видео", "tracks": "Трек", "podcast/i_like": "Я_like",
    "podcast/grani-podcast": "Радиошоу", "reports": "Репортаж", "events": "Событие",
}
KIND_NAMES = {
    "album": "Альбомы", "compilation": "Подборки", "ep": "Синглы и EP",
    "mix": "Музыкальные миксы", "special": "Спецвыпуски",
}
ACTIONS = {"compilation": "Читать подборку", "album": "Читать обзор"}

COMPILATION_RE = re.compile(
    r"лучш|дайджест|digest|пластинок|разочаров|ниже радаров|best of|antibest", re.I)
EP_RE = re.compile(r"синглы|коротк\w+ релиз|малые формы|\b[EЕ][PР]\b|E\.P", re.I)
SPECIAL_RE = re.compile(r"best|guest|лучш", re.I)
# Artist "Album" (Label, 2011)
ALBUM_RE = re.compile(r'^([^"«“”»]+?)\s*["«“]([^"«“”»]+)["»”]\s*\((?:(.+?),\s*)?(\d{4})\)$')
RANK_RE = re.compile(r"^\s*(\d{1,3})\.\s*(\S.*)$", re.S)
CUE_RE = re.compile(
    r"TRACK\s+(\d+)\s+AUDIO\s+TITLE\s+\"(.*?)\"\s+PERFORMER\s+\"(.*?)\"\s+INDEX\s+01\s+(\d+):(\d+)",
    re.S)
FORMAT_RE = re.compile(r"^(mp3|ogg|aac|m4a|flac|cue)\b", re.I)
SENTENCE_RE = re.compile(r"(?<=[.!?…])\s+")


def plain(text):
    """Metadata went through WordPress and Pelican, so entities can be escaped twice."""
    text = unescape(unescape(str(text or "")))
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text)).strip()


def shorten(text, limit):
    text = plain(text)
    if len(text) <= limit:
        return text
    result = ""
    for sentence in SENTENCE_RE.split(text):
        if len(result) + len(sentence) + 1 > limit:
            break
        result = f"{result} {sentence}".strip()
    if len(result) >= 40:
        return result
    return text[:limit].rsplit(" ", 1)[0].rstrip(" ,.;:—–-") + "…"


# --- embeds ------------------------------------------------------------------

def mixcloud_key(markup):
    match = re.search(r"feed=([^&\"]+)", unescape(markup))
    if not match:
        return None
    path = urlparse(unquote(match[1])).path
    path = re.sub(r"^/api/1/cloudcast", "", path)
    return re.sub(r"\.json$", "", path).rstrip("/") + "/"


def flash_replacement(markup):
    """URL of the HTML5 player that replaced a Flash one, if the service has it."""
    text = unescape(markup)
    if "mixcloud" in text:
        key = mixcloud_key(markup)
        return key and "https://www.mixcloud.com/widget/iframe/?hide_cover=1&feed=" + key, "audio"
    match = re.search(r"youtube(?:-nocookie)?\.com/v/([\w-]{11})", text)
    if match:
        return f"https://www.youtube.com/embed/{match[1]}", "video"
    match = re.search(r"vimeo\.com/moogaloop\.swf\?[^\"]*clip_id=(\d+)", text)
    if match:
        return f"https://player.vimeo.com/video/{match[1]}", "video"
    match = re.search(r"player\.soundcloud\.com/player\.swf\?([^\"]+)", text)
    if match and "url" in parse_qs(match[1]):
        return "https://w.soundcloud.com/player/?url=" + parse_qs(match[1])["url"][0], "audio"
    return None, None


def modern_bandcamp(frame, src):
    """Rewrite any Bandcamp embed to the current player.

    The old sizes (v=2 venti, grande, tall...; medium) are no longer styled by Bandcamp.
    """
    options = dict(re.findall(r"(\w+)=(\w+)", src))
    size = options.get("size", "")
    height = re.search(r"\d+", frame.get("height") or "")
    keep = [f"{key}={options[key]}" for key in ("album", "license_id", "track") if key in options]
    colours = ["bgcol=dce1e1", "linkcol=5c6e73"]
    if size in ("small", "short"):
        layout, pixels = ["size=small", *colours], 42
    elif size in ("grande2", "grande3"):  # these had a track list
        layout = ["size=large", *colours, "artwork=small"]
        pixels = max(int(height[0]) if height else 0, 300)
    else:
        layout, pixels = ["size=large", *colours, "tracklist=false", "artwork=small"], 120
    path = "/".join([*keep[:1], *layout, *keep[1:], "transparent=true"])
    frame["src"] = f"https://bandcamp.com/EmbeddedPlayer/{path}/"
    frame["style"] = f"border:0;width:100%;height:{pixels}px"
    for name in ("width", "height"):
        if frame.has_attr(name):
            del frame[name]


def modernise_embeds(soup):
    for node in soup.find_all(["object", "embed"]):
        if node.decomposed or node.find_parent("object"):
            continue
        markup = str(node)
        url, kind = flash_replacement(markup)
        if url:
            frame = soup.new_tag("iframe", src=url, allowfullscreen="")
            frame["height"] = "120" if kind == "audio" else "315"
            node.replace_with(frame)
        elif "podfm.ru" in markup:
            node.decompose()  # Flash only; the mp3 follows as <audio> where it exists

    for frame in soup.find_all("iframe"):
        src = frame.get("src", "")
        src = re.sub(r"^(?:http:)?//", "https://", src)  # http frames are blocked on https pages
        host = urlparse(src).netloc
        frame["src"] = src
        frame["loading"] = "lazy"
        for name in ("style", "frameborder"):
            del frame[name]
        if not frame.get("title"):
            frame["title"] = "Плеер " + host.replace("www.", "").replace("player.", "")
        if "youtube" in host or "vimeo" in host:
            wrapper = soup.new_tag("div", attrs={"class": "embed embed--video"})
        else:
            wrapper = soup.new_tag("div", attrs={"class": "embed embed--audio"})
            if "bandcamp" in host:
                wrapper["data-bandcamp"] = ""
                modern_bandcamp(frame, src)
        if frame.has_attr("class"):
            del frame["class"]  # alignleft/alignright would float it out of the wrapper
        frame.wrap(wrapper)


def player_markup(source, title):
    if source["type"] == "audio":
        data = f'data-audio="{escape(source["url"])}"'
        fallback = f'<noscript><audio controls preload="none" src="{escape(source["url"])}"></audio></noscript>'
    else:
        data = f'data-frame="{escape(source["url"])}"'
        fallback = f'<noscript><iframe src="{escape(source["url"])}" height="120"></iframe></noscript>'
    return (
        f'<div class="player" {data}>'
        f'<button class="play" type="button" aria-label="Слушать: {escape(title)}"></button>'
        f'<div class="player__body"><div class="player__info"><span>{escape(title)}</span>'
        f'<span class="player__time">00:00</span></div>'
        f'<div class="player__bar"><i></i></div></div>{fallback}</div>')


# --- body clean-up -----------------------------------------------------------

def unwrap_block(node):
    """Lift a block out of the <p>/<div> that holds nothing else."""
    parent = node.parent
    if parent and parent.name in ("p", "div") and "embed" not in parent.get("class", []):
        rest = [c for c in parent.children if c is not node
                and not (isinstance(c, NavigableString) and not c.strip())
                and getattr(c, "name", None) != "br"]
        if not rest and parent.parent is not None:
            parent.replace_with(node)


def clean(soup):
    for node in soup.find_all(style=True):
        style = node["style"]
        style = re.sub(r"(?:text-align\s*[:=]\s*justify|text-indent\s*:[^;]*|font-family\s*:[^;]*"
                       r"|color\s*:[^;]*)\s*;?", "", style).strip(" ;")
        if style:
            node["style"] = style
        else:
            del node["style"]
    for node in soup.find_all("p"):
        if not node.get_text(strip=True).replace("\xa0", "") and not node.find(True):
            node.decompose()
    for link in soup.find_all("a", href=re.compile(r"^(?:https?:)?//")):
        link["target"] = "_blank"
    for image in soup.find_all("img"):
        image["loading"] = "lazy"
        if image.get("alt") is None:
            image["alt"] = ""


def rank_entries(soup):
    """`<p><strong>33. Artist "Album" (Label)</strong>` -> numbered heading."""
    found = 0
    for strong in soup.find_all(["strong", "b"]):
        parent = strong.parent
        if parent is None or parent.name != "p":
            continue
        before = "".join(str(s) for s in strong.previous_siblings).strip()
        match = RANK_RE.match(strong.get_text())
        number, title = None, None
        if match and not before:
            number, title = match[1], match[2]
        elif re.fullmatch(r"\d{1,3}\.", before):
            # `<p>100. <b>Artist</b> <i>"Album"</i>`: leave as is, the title is split up
            continue
        if not title:
            continue
        heading = soup.new_tag("h3", attrs={"class": "rank", "id": f"n{number}"})
        num = soup.new_tag("span", attrs={"class": "rank__number"})
        num.string = (number).zfill(2)
        text = soup.new_tag("span")
        text.string = re.sub(r"\s+", " ", title).strip()
        heading.extend([num, text])
        parent.insert_before(heading)
        strong.decompose()
        while parent.contents and (getattr(parent.contents[0], "name", None) == "br"
                                   or not str(parent.contents[0]).strip()
                                   or (parent.contents[0].name in ("strong", "b")
                                       and not parent.contents[0].get_text(strip=True))):
            parent.contents[0].extract()
        if not parent.contents:
            parent.decompose()
        found += 1
    if found:
        # Unnumbered entries before the list proper use the same heading, minus the number
        for strong in soup.find_all("strong"):
            parent = strong.parent
            if (parent is not None and parent.name == "p" and strong.get_text(strip=True)
                    and strong.get_text(strip=True) == parent.get_text(strip=True)):
                text = re.sub(r"\s+", " ", parent.get_text()).strip()
                parent.name = "h3"
                parent.attrs = {"class": "rank"}
                parent.string = text
    return found


def drop_lead_image(soup, image):
    """The cover is already shown in the header."""
    if not image:
        return
    stem = re.sub(r"\.\w+$", "", Path(image).name)
    for node in soup.find_all("img", limit=2):
        src = Path(unquote(node.get("src", ""))).name
        if re.sub(r"(?:-\d+x\d+)?\.\w+$", "", src) == stem:
            holder = node.parent if node.parent.name == "a" else node
            parent = holder.parent
            holder.extract()
            if parent is not None and parent.name == "p" and not parent.get_text(strip=True) \
                    and not parent.find(True):
                parent.decompose()
            return


# --- podcasts ----------------------------------------------------------------

def extract_tracks(soup):
    text = re.sub(r"[ \t\xa0]+", " ", soup.get_text("\n"))
    text = re.sub(r"\n\s*", "\n", text)
    cue = [SimpleNamespace(artist=m[3], title=m[2], time=f"{int(m[4]):02d}:{m[5]}")
           for m in CUE_RE.finditer(text)]
    for block in soup.find_all("blockquote"):
        if "TRACK 01 AUDIO" in block.get_text():
            block.name = "details"
            summary = soup.new_tag("summary")
            summary.string = "Cue"
            block.insert(0, summary)

    listed = []
    for node in soup.find_all(["ul", "ol"]):
        items = [li.get_text(" ", strip=True).rstrip(";. ") for li in node.find_all("li")]
        pairs = [re.split(r"\s+[-–—]\s+", item, maxsplit=1) for item in items]
        if len(items) >= 4 and sum(len(p) == 2 for p in pairs) >= len(items) * 0.8 \
                and not node.find("a"):
            listed = [SimpleNamespace(artist=p[0], title=p[1] if len(p) == 2 else "", time="")
                      for p in pairs]
            node.decompose()
            break
    if cue and (not listed or len(cue) == len(listed)):
        return cue
    return listed


def extract_downloads(soup):
    """Turn "Скачать в mp3 (128 kbps, 50 MB), ogg, ..." lines into a list of files."""
    downloads, seen = [], set()
    for node in soup.find_all("p"):
        links = [a for a in node.find_all("a", href=True)
                 if FORMAT_RE.match(a.get_text(strip=True))]
        text = node.get_text(" ", strip=True)
        dedicated = bool(links) and len(text) < 260 and not node.find("audio") \
            and re.match(r"[CС]качать|cue|mp3", text, re.I)
        for link in links:
            name = FORMAT_RE.match(link.get_text(strip=True))[1].lower()
            following = link.next_sibling
            detail = re.match(r"\s*\(([^)]*)\)", following) if isinstance(following, str) else None
            inner = re.search(r"\(([^)]*)\)", link.get_text())
            if name not in seen:
                seen.add(name)
                downloads.append(SimpleNamespace(
                    format=name.upper(), url=link["href"],
                    detail=(detail or inner)[1].strip() if detail or inner else ""))
            if dedicated:
                if detail:
                    following.replace_with(following[detail.end():])
                link.decompose()
        if dedicated:
            # Whatever the author added after the links stays in the text
            rest = re.sub(r"\s+", " ", node.get_text(" ", strip=True))
            rest = re.sub(r"^[CС]качать(?:\s+в)?\s*:?", "", rest, flags=re.I)
            rest = re.sub(r"^(?:[\s,.:;]|и\s)+", "", rest)
            if len(re.findall(r"\w+", rest)) < 1:
                node.decompose()
            elif not node.find(["a", "img", "iframe"]):
                node.string = rest
    return downloads


def lift_intro(soup, view):
    """Show a short opening paragraph in the header instead of repeating it below."""
    first = next((p for p in soup.find_all("p") if p.get_text(strip=True)), None)
    if first is None or first.find(["a", "img", "iframe", "br"]):
        return
    text = plain(first.get_text())
    letters = lambda value: re.sub(r"\W+", "", value)
    if len(text) <= 420 and letters(text).startswith(letters(view.lead)[:40]):
        view.lead = text
        first.decompose()


def extract_source(soup):
    source = None
    audio = soup.find("audio", src=True)
    if audio:
        source = {"type": "audio", "url": re.sub(r"^http:", "https:", audio["src"])}
        holder = audio.find_parent("p") or audio
        holder.decompose()
    for box in soup.find_all("div", class_="embed--audio"):
        frame = box.find("iframe")
        if frame and "mixcloud.com" in frame["src"]:
            source = source or {"type": "frame", "url": frame["src"]}
            box.decompose()
            break
    # "<title> by Arrhythmia Sound on Mixcloud" credit lines of the old widget
    for link in soup.find_all("a", href=re.compile(r"mixcloud\.com/.*utm_source=widget")):
        if link.decomposed:
            continue
        holder = link.find_parent(["p", "div"]) or link
        if len(holder.get_text(strip=True)) < 160:
            holder.decompose()
    return source


# --- article -----------------------------------------------------------------

def build_view(article):
    title = plain(article.title)
    category = article.category.slug
    tags = [t.name for t in getattr(article, "tags", [])]
    genres = [plain(t) for t in tags if not re.match(r"best\d{4}$", t)]
    view = SimpleNamespace(
        title=title, category=category, genres=genres, number=None, album=None, kinds=[],
        year=article.date.year, source=None, player="", tracks=[], downloads=[],
        image=getattr(article, "image", None), layout="article", comments="", related=[],
        excerpt=shorten(getattr(article, "summary", ""), 170))
    view.lead = shorten(getattr(article, "summary", ""), 240)

    if category == REVIEWS:
        album = ALBUM_RE.match(title)
        if album:
            view.album = SimpleNamespace(artist=album[1], name=album[2], label=album[3], year=album[4])
            view.title = f"{album[1]} — {album[2]}"
            view.year = int(album[4])
        compilation = bool(COMPILATION_RE.search(title)
                           or any(re.match(r"best\d{4}$", t) for t in tags))
        view.kinds = ["compilation" if compilation else "album"]
        if EP_RE.search(title):
            view.kinds.append("ep")
            if not compilation:
                view.kinds.remove("album")
        if compilation:
            year = re.search(r"\b(20\d\d)\b", title)
            view.year = int(year[1]) if year else view.year
        view.label = "Подборка" if compilation else "Обзор альбома"
        view.action = "Читать подборку" if compilation else "Читать обзор"
        view.layout = "ranking" if compilation else "review" if view.image else "article"
    elif category in AUDIO_CATEGORIES:
        view.layout = "podcast"
        view.label = LABELS[category]
        number = re.search(r"(?:#|№|_like_)\s*(\d+)", title)
        view.number = number and number[1]
        view.kinds = ["special" if SPECIAL_RE.search(title) else "mix"]
        view.action = "Слушать выпуск"
        view.numbered_cover = bool(view.number and title.startswith("Arrhythmia"))
    else:
        view.label = LABELS.get(category, plain(article.category.name))
        view.action = "Читать"
    view.meta = view.label + (f" / Выпуск {int(view.number):02d}" if view.number else f" / {view.year}")

    if "template" not in article.metadata:  # posts with their own template do not use the view
        soup = BeautifulSoup(article._content, "html.parser")
        comments = soup.find("section", class_="comments")
        if comments:
            comments.extract()
            for time in comments.find_all("time"):
                time.string = re.sub(r"(\d{4}) (\d)", r"\1 · \2", time.get_text())
            view.comments = str(comments)
        modernise_embeds(soup)
        if view.layout == "podcast":
            view.source = extract_source(soup)
            view.tracks = extract_tracks(soup)
            view.downloads = extract_downloads(soup)
            lift_intro(soup, view)
        if view.layout in ("review", "podcast", "ranking"):
            drop_lead_image(soup, view.image or "/uploads/aslogo-square.jpg")
        if view.layout == "ranking":
            rank_entries(soup)
        for box in soup.find_all("div", class_="embed"):
            unwrap_block(box)
        clean(soup)
        if view.source:
            view.player = player_markup(view.source, view.title)
        view.body = str(soup).strip()
        view.has_text = bool(soup.get_text(strip=True) or soup.find(["img", "iframe"]))
    article.view = view


def related(article, pool):
    tags = set(article.view.genres)
    others = [a for a in pool if a is not article and a.category == article.category and a.view.image]
    others.sort(key=lambda a: (a.view.layout != article.view.layout,
                               -len(tags & set(a.view.genres)),
                               abs((a.date - article.date).total_seconds())))
    return others[:2]


def prepare(generator):
    everything = generator.articles + generator.translations
    for article in everything:
        build_view(article)
    for article in everything:
        article.view.related = related(article, generator.articles)

    by_slug = {a.slug: a for a in generator.articles}

    def pick(name):
        slug = generator.settings.get(name)
        if slug and slug not in by_slug:
            raise ValueError(f"{name}: no article with slug {slug!r}")
        return by_slug.get(slug)

    reviews = [a for a in generator.articles if a.category.slug == REVIEWS]
    podcasts = [a for a in generator.articles if a.category.slug == PODCASTS]
    album = pick("HOME_ALBUM") or next(a for a in reviews if a.view.layout == "review")
    history = [by_slug[s] for s in generator.settings.get("HOME_ARCHIVE", []) if s in by_slug]
    generator.context["home"] = SimpleNamespace(
        album=album,
        reviews=[a for a in reviews if a.view.image and a is not album][:2],
        podcast=pick("HOME_PODCAST") or podcasts[0],
        archive=history or [a for a in generator.articles if a.date.year < reviews[0].date.year][:3])
    generator.context["KIND_NAMES"] = KIND_NAMES


def listing_name(category):
    return "listing-" + category.slug.replace("/", "-") + ".json"


def write_listings(generator, writer):
    """Data for the client-side filters of the category pages."""
    target = Path(generator.output_path) / generator.settings["THEME_STATIC_DIR"]
    target.mkdir(parents=True, exist_ok=True)
    for category, articles in generator.categories:
        rows = [{"t": a.view.title, "u": a.url, "m": a.view.meta, "x": a.view.excerpt,
                 "i": a.view.image, "k": a.view.kinds, "y": a.view.year, "a": a.view.action,
                 "n": a.view.number if getattr(a.view, "numbered_cover", False) else None}
                for a in articles]
        (target / listing_name(category)).write_text(
            json.dumps(rows, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def add_filters(pelican):
    filters = pelican.settings.setdefault("JINJA_FILTERS", {})
    filters.setdefault("plain", plain)
    filters.setdefault("shorten", shorten)
    filters.setdefault("listing_name", listing_name)


def register():
    signals.initialized.connect(add_filters)
    signals.article_generator_finalized.connect(prepare)
    signals.article_writer_finalized.connect(write_listings)
