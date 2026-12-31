"""Convert content/posts/*.html and content/pages/*.html to Markdown with frontmatter, without losing anything.

Every block is rendered back with Pelican's own Markdown settings and compared with the
original. A block that Markdown cannot express (players, comments, old Flash objects,
styled layouts) stays in the file as plain HTML, which Markdown allows.

Columns (`div.col`) keep their tag, with Markdown inside.

Posts with their own `template` are complete HTML designs and are left alone.
Usage: python tools/html2md.py [--dry-run]
"""
import collections
import html
import re
import sys
from pathlib import Path

from bs4 import BeautifulSoup, Comment, NavigableString
from markdown import Markdown
from pelican.settings import DEFAULT_CONFIG

CONTENT = Path(__file__).resolve().parent.parent / "content"
WS = r"[ \t\r\n]+"
MEDIA = {"iframe", "audio", "object", "video"}
# WordPress leftovers that no stylesheet uses; the theme's plugin drops the same styles
INERT_STYLE = re.compile(r"(?:text-align\s*[:=]\s*justify|text-indent\s*:[^;]*|font-family\s*:[^;]*"
                         r"|(?<![-\w])color\s*:[^;]*)\s*;?", re.I)
INERT_CLASS = re.compile(r"wp-image-\d+|size-\w+|alignnone|drops[hw]*as?h?[od]+w|shutter")
SAME = {"b": "strong", "i": "em"}
BLOCKS = ["p", "h1", "h2", "h3", "h4", "h5", "ul", "ol", "div", "table", "blockquote", "figure", "details", "section"]
INLINE = ("a", "strong", "b", "em", "i", "img", "br", "span", "small", "del", "sup")
FRAMES = ("iframe", "object")
IMG_ATTRS = ("src", "alt", "title", "width", "height", "class", "style", "align", "loading")
BOOLEAN = ("seamless", "allowfullscreen", "controls", "webkitallowfullscreen", "mozallowfullscreen")


def markdown(text):
    settings = DEFAULT_CONFIG["MARKDOWN"]
    return Markdown(extensions=[*settings["extension_configs"]],
                    extension_configs=settings["extension_configs"],
                    output_format=settings["output_format"]).convert(text)


# --- clean-up and comparison -------------------------------------------------

def tidy(root):
    """Drop attributes and wrappers that have no effect on the page."""
    for node in root.find_all(True):
        if node.find_parent(id="comments") or node.get("id") == "comments":
            continue
        if "style" in node.attrs and node.name not in MEDIA:
            node["style"] = INERT_STYLE.sub("", node["style"]).strip(" ;")
        if node.name == "iframe":
            # A link for browsers without iframes; anything else would be lost text
            if not re.fullmatch(r"\s*(?:<a [^>]*>[^<]*</a>)?\s*", node.get_text()):
                raise ValueError(f"text inside an iframe: {node.get_text()[:80]!r}")
            node.clear()
        if node.name == "img":
            classes = [c for c in node.get("class", []) if not INERT_CLASS.fullmatch(c)]
            node["class"] = classes
            if any(c in ("alignleft", "alignright") for c in classes):
                # the theme sets these margins itself
                node["style"] = re.sub(r"margin-(?:left|right)\s*:[^;]*;?", "", node.get("style", "")).strip(" ;")
            for name in [n for n in node.attrs if n not in IMG_ATTRS]:
                del node[name]  # border="0" and remains of broken quotes
        for name in ("href", "src"):
            if node.get(name):  # as browsers do
                node[name] = re.sub(r"[\r\n\t]+", "", node[name]).strip()
        if node.name == "p" and node.get("dir") == "ltr":
            del node["dir"]
        for name in ("title", "alt"):
            if name in node.attrs:
                node[name] = re.sub(r"\s+", " ", node[name]).strip()
        for name in ("style", "class", "title"):
            if name in node.attrs and not node[name]:
                del node[name]
    own = [n for n in root.find_all(True) if n.get("id") != "comments" and not n.find_parent(id="comments")]
    for node in reversed(own):
        if node.name == "span" and not node.attrs:
            node.unwrap()
        elif node.name == "div" and not node.attrs:
            if node.find(BLOCKS):
                node.unwrap()
            else:
                node.name = "p"  # a line of its own
        elif node.name in ("strong", "b", "em", "i", "span", "a") and not node.find(True) and not node.get_text(strip=True):
            node.replace_with(node.get_text())  # empty
        elif node.name == "p" and node.find(BLOCKS):
            node.unwrap()  # <p> cannot hold blocks: browsers close it before them
        elif node.name == "p":
            split_frames(root, node)
    for node in root.find_all("p"):
        if not node.find(True) and not node.find_parent(id="comments") and not node.get_text().strip(" \t\r\n"):
            node.extract()
    wrap_loose(root)
    for column in root.select("div.col"):
        wrap_loose(column)
    root.smooth()
    return root


def wrap_loose(root):
    """Text that sits directly in the body gets its own paragraph, as Markdown does it."""
    run = []

    def flush():
        if any(not isinstance(n, NavigableString) or n.strip() for n in run):
            para = parse("").new_tag("p")
            run[0].insert_before(para)
            para.extend(list(run))
        run.clear()

    for node in list(root.children):
        if isinstance(node, Comment):
            continue
        if isinstance(node, NavigableString) or node.name in INLINE and not node.find(BLOCKS):
            run.append(node)
        else:
            flush()
    flush()


def close_frames(html):
    """An iframe that was never closed hides the text up to the next `</iframe>`."""
    def fix(match):
        inner = re.sub(r"^/iframe>", "", match[2])
        if re.fullmatch(r"\s*(?:<a [^>]*>[^<]*</a>)?\s*", inner):
            return match[0]
        return match[1] + "</iframe>" + inner
    return re.sub(r"(<iframe\b[^>]*>)((?:(?!</iframe>).)*)</iframe>", fix, html, flags=re.S)


def split_frames(root, node):
    """A player becomes a block on the page, so the browser ends the paragraph before it."""
    frames = [c for c in node.children if getattr(c, "name", None) in FRAMES]
    if not frames:
        return
    doc = parse("")
    pieces, current = [], []
    for child in list(node.children):
        child.extract()
        if child in frames and any(child is f for f in frames):
            pieces += [current, child]
            current = []
        else:
            current.append(child)
    pieces.append(current)
    for piece in pieces:
        if isinstance(piece, list):
            blank = lambda n: getattr(n, "name", None) == "br" or isinstance(n, NavigableString) and not n.strip()
            while piece and blank(piece[0]):
                piece.pop(0)
            while piece and blank(piece[-1]):
                piece.pop()
            if not piece:
                continue
            para = doc.new_tag("p", attrs=dict(node.attrs))
            para.extend(piece)
            node.insert_before(para)
        else:
            node.insert_before(piece)
        node.insert_before("\n")
    node.extract()


def canon(root):
    """A form in which two fragments are equal if they look and behave the same."""
    out = []

    def walk(node):
        for child in node.children:
            if isinstance(child, Comment):
                continue
            if isinstance(child, NavigableString):
                out.append(("t", re.sub(WS, " ", str(child))))
                continue
            kids = [c for c in child.children if not (isinstance(c, NavigableString) and not c.strip(" \t\r\n"))]
            if child.name == "p" and not child.attrs and len(kids) == 1 and kids[0].name in MEDIA:
                walk(child)
                continue
            attrs = {k: " ".join(v) if isinstance(v, list) else v for k, v in child.attrs.items()}
            if child.name == "img":
                attrs.setdefault("alt", "")
            if child.name == "a":
                attrs.pop("target", None)  # the plugin opens external links in a new tab
            name = SAME.get(child.name, child.name)
            out.append(("<", name, tuple(sorted(attrs.items()))))
            walk(child)
            out.append((">", name))
    walk(root)
    # Spaces just inside an inline tag are the same as spaces just outside it
    merged, inline = [], {"strong", "em", "a", "span", "del", "sup", "small", "font"}
    text = ""
    for item in [*out, None]:
        if item and item[0] == "t":
            text += item[1]
            continue
        core = re.sub(" +", " ", text).strip(" ")
        if text[:1] == " ":
            merged.append(" ")
        if core:
            merged.append(core)
            if text[-1:] == " ":
                merged.append(" ")
        if item:
            merged.append(item)
        text = ""
    # Order of " " against inline tags does not matter: keep one per run of tags
    result, run, space = [], [], False
    for item in [*merged, None]:
        if item == " ":
            space = True
        elif isinstance(item, tuple) and item[1] in inline:
            run.append(item)
        else:
            if run or space:
                edge = lambda x: x is None or isinstance(x, tuple) and x[1] not in ("img", "audio")
                # spaces at the edges of a block are not shown
                shown = not edge(item) and not edge(result[-1] if result else None)
                # <strong><em> and <em><strong> are the same
                i = 0
                while i < len(run):
                    j = i
                    while j < len(run) and run[j][0] == run[i][0]:
                        j += 1
                    result += sorted(run[i:j])
                    i = j
                if space and shown:
                    result.append(" ")
            run, space = [], False
            if item is not None:
                result.append(item)
    return result


def parse(text):
    return BeautifulSoup(text, "html.parser")


def same(original, text):
    return canon(tidy(parse(str(original)))) == canon(tidy(parse(markdown("\n" + text))))  # "\n": not frontmatter


# --- HTML to Markdown --------------------------------------------------------

def raw(node):
    text = str(node)
    for name in BOOLEAN:
        text = re.sub(rf'\b{name}=""', name, text)
    return text


def escape(text, full):
    text = text.replace("\\", "\\\\").replace("*", "\\*").replace("`", "\\`")
    if full:
        text = re.sub(r"([_\[\]{}])", r"\\\1", text)
    else:
        text = re.sub(r"(?<!\w)_|_(?!\w)", r"\\_", text)
    text = re.sub(r"&(?=#?\w+;)", "&amp;", text)
    text = re.sub(r"<(?=[\w/!?])", "&lt;", text)
    return text.replace("\xa0", "&nbsp;")


def attributes(node, skip=()):
    parts = []
    for name, value in node.attrs.items():
        if name in skip:
            continue
        if name == "class":
            parts += ["." + c for c in value]
        else:
            value = " ".join(value) if isinstance(value, list) else value
            parts.append(f"{name}={value}" if re.fullmatch(r"[\w%.-]+", value) else f'{name}="{value}"')
    return " ".join(parts)


def target(url, title):
    url = re.sub(r"&(?=#?\w+;)", "&amp;", url)
    if re.search(r"[()\s]", url):
        url = f"<{url}>"
    return url + (f' "{title}"' if title else "")


def inline(node, full):
    out = ""
    for child in node.children:
        if isinstance(child, Comment):
            out += f"<!--{child}-->"
        elif isinstance(child, NavigableString):
            out += escape(re.sub(WS, " ", str(child)), full)
        elif child.name == "br":
            out = out.rstrip(" ") + "<br>\n"
        elif child.name in ("strong", "b", "em", "i") and not child.attrs:
            mark = "**" if child.name in ("strong", "b") else "*"
            inner = inline(child, full)
            core = inner.strip(" \n")
            if core:
                out += inner[:len(inner) - len(inner.lstrip(" \n"))] + mark + core + mark + inner[len(inner.rstrip(" \n")):]
            else:
                out += inner
        elif child.name == "a" and child.get("href"):
            inner = inline(child, full)
            core = inner.strip(" ")
            extra = attributes(child, ("href", "title", "target"))
            out += (" " if inner[:1] == " " else "") + f"[{core}]({target(child['href'], child.get('title'))})"
            out += (f"{{{extra}}}" if extra else "") + (" " if inner[-1:] == " " and inner.strip() else "")
        elif child.name == "img":
            extra = attributes(child, ("src", "alt", "title"))
            out += f"![{child.get('alt', '')}]({target(child['src'], child.get('title'))})" + (f"{{{extra}}}" if extra else "")
        elif child.name in MEDIA:
            out += raw(child)
        else:
            shell = raw(child)
            inner = child.decode_contents()
            start = shell[:shell.index(">") + 1]
            out += start + inline(child, full) + f"</{child.name}>" if inner else shell
    return out


def guard_line_starts(text):
    lines = []
    for line in text.split("\n"):
        line = line.strip(" ")
        line = re.sub(r"^(#|>|[-+](?=\s)|:(?=\s)|={2,}|-{2,})", r"\\\1", line)
        line = re.sub(r"^(\d+)\.(?=\s)", r"\1\\.", line)
        lines.append(line)
    return "\n".join(lines).strip("\n ")


def block(node, full):
    """Markdown for one block, or None if there is no Markdown for it."""
    name = node.name
    if name == "p":
        kids = [c for c in node.children if not (isinstance(c, NavigableString) and not c.strip(" \t\r\n"))]
        if len(kids) == 1 and getattr(kids[0], "name", None) in MEDIA and not node.attrs:
            return raw(kids[0])
        text = guard_line_starts(inline(node, full))
        return text + (f"\n{{: {attributes(node)} }}" if node.attrs and text else "")
    if name == "hr" and not node.attrs:
        return "---"
    if re.fullmatch(r"h[1-6]", name):
        extra = attributes(node)
        return "#" * int(name[1]) + " " + inline(node, full).strip() + (f" {{: {extra} }}" if extra else "")
    if name in ("ul", "ol") and not node.attrs:
        items = [c for c in node.children if not isinstance(c, NavigableString)]
        lines = []
        for number, item in enumerate(items, 1):
            if item.name != "li" or item.attrs or item.find(["ul", "ol", "p", "div"]):
                return None
            text = guard_line_starts(inline(item, full)).replace("\n", "\n    ")
            lines.append((f"{number}." if name == "ol" else "-") + " " + text)
        return "\n".join(lines)
    if name == "blockquote" and not node.attrs:
        parts = [block(c, full) for c in node.children if not isinstance(c, NavigableString)]
        loose = any(isinstance(c, NavigableString) and c.strip() for c in node.children)
        if loose or not parts or None in parts:
            return None
        return "\n".join(("> " + line).rstrip() for line in "\n\n".join(parts).split("\n"))
    return None


def convert_body(body, stats):
    return convert_blocks(tidy(body), stats)


def convert_blocks(body, stats):
    blocks = []
    for node in list(body.children):
        if isinstance(node, Comment):
            continue
        if isinstance(node, NavigableString):
            continue
        if node.name == "div" and "col" in node.get("class", []):
            inside = collections.Counter()
            text = f'{raw(node).split(">")[0]} markdown="1">\n\n{convert_blocks(node, inside)}\n\n</div>'
            if same(node, text):
                blocks.append(text)
                stats.update(inside)
                continue
        for full in (False, True):
            text = block(node, full)
            if text is not None and same(node, text):
                blocks.append(text)
                stats["markdown"] += 1
                break
        else:
            blocks.append(raw(node))
            stats["html " + node.name] += 1
    return "\n\n".join(blocks)


def convert(path, stats):
    source = parse(close_frames(path.read_text(encoding="utf-8")))
    meta = [(m["name"], m["content"]) for m in source.find_all("meta")]
    if "template" in dict(meta):
        return None
    lines = ["---", "title: " + source.title.get_text().strip()]
    for name, value in meta:
        # browsers ignore a line break inside a URL
        value = re.sub(r"[\r\n\t]+", "", value) if name == "image" else re.sub(r"\s+", " ", value)
        value = value.strip()
        if name == "summary":  # Pelican renders it as Markdown; it is stored as escaped text
            value = escape(html.unescape(value), False)
            value = guard_line_starts(value)
        lines.append(f"{name}: {value}")
    text = "\n".join([*lines, "---", "", convert_body(source.body, stats), ""])
    rendered = tidy(parse(markdown(text)))
    if canon(rendered) != canon(tidy(parse(str(source.body.decode_contents())))):
        stats["MISMATCH"] += 1
        print("whole-file mismatch:", path.name)
        if "--verbose" in sys.argv:
            pairs = zip(canon(tidy(parse(str(source.body.decode_contents())))), canon(rendered))
            print(next(((a, b) for a, b in pairs if a != b), "one is longer"))
    return text


def main():
    stats = collections.Counter()
    results = {}
    for path in sorted([*CONTENT.glob("posts/*.html"), *CONTENT.glob("pages/*.html")]):
        text = convert(path, stats)
        if text is None:
            print("kept as HTML (own template):", path.name)
        else:
            results[path] = text
    print(f"{len(results)} files:", dict(stats.most_common()))
    if stats["MISMATCH"]:
        sys.exit("nothing written")
    if "--dry-run" not in sys.argv:
        for path, text in results.items():
            path.with_suffix(".md").write_text(text, encoding="utf-8")
            path.unlink()


if __name__ == "__main__":
    main()
