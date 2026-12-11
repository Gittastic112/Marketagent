"""Map an HTML exhibit's visible text to Python character positions in the stored original."""
from array import array
from html import unescape
from html.parser import HTMLParser
import re


HTML_ROOT = re.compile(r"<(?:html|body)\b", re.I)
HTML_FRAGMENT = re.compile(r"\s*(?:<!doctype\s+html\b|<(?:div|p|table|span|article|section|h[1-6])(?:\s|>|/))", re.I)
BLOCK = frozenset("address article aside blockquote br caption dd div dl dt footer h1 h2 h3 h4 h5 h6 header hr li main ol p pre section table tr ul".split())
VOID = frozenset("area base br col embed hr img input link meta param source track wbr".split())
HIDDEN = frozenset("head script style template noscript ix:hidden ix:header".split())


class VisibleText(HTMLParser):
    def __init__(self, source: str, base: int):
        super().__init__(convert_charrefs=False)
        self.original = source
        self.base = base
        self.lines = [base] + [m.end() for m in re.compile("\n").finditer(source, base)]
        self.parts = []
        self.starts = array("I")
        self.ends = array("I")
        self.stack = []
        self.hidden_depth = 0
        self.separator = ""
        try:
            self.feed(source[base:])
            self.close()
        except (ValueError, AssertionError):
            # Malformed markup cannot establish a reliable original span.
            self.parts.clear()
        self.body = "".join(self.parts)

    def _offset(self):
        line, column = self.getpos()
        return self.lines[line - 1] + column

    def _space(self, kind):
        if kind == "\n\n" or not self.separator:
            self.separator = kind

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        style = re.sub(r"\s", "", (attrs.get("style") or "").lower())
        hidden = tag in HIDDEN or "hidden" in attrs or (attrs.get("aria-hidden") or "").lower() == "true" \
            or "display:none" in style or "visibility:hidden" in style
        if tag not in VOID:
            self.stack.append((tag, hidden))
            self.hidden_depth += hidden
        if not self.hidden_depth:
            if tag in BLOCK:
                self._space("\n\n")
            elif tag in {"td", "th"}:
                self._space(" ")

    def handle_endtag(self, tag):
        # Old EDGAR HTML can omit optional closing tags. Do not let an unmatched
        # end tag accidentally lift an enclosing display:none or ix:hidden boundary.
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                self.hidden_depth -= sum(item[1] for item in self.stack[i:])
                del self.stack[i:]
                break
        if not self.hidden_depth and tag in BLOCK:
            self._space("\n\n")

    def _append(self, visible: str, start: int, end: int, linear: bool):
        if self.hidden_depth:
            return
        for part in re.finditer(r"\s+|\S+", visible):
            token = part.group()
            if token.isspace():
                self._space(" ")
                continue
            a = start + part.start() if linear else start
            b = start + part.end() if linear else end
            if self.parts and self.separator:
                self.parts.append(self.separator)
                self.starts.extend([self.ends[-1]] * len(self.separator))
                self.ends.extend([a] * len(self.separator))
            self.separator = ""
            self.parts.append(token)
            if linear:
                self.starts.extend(range(a, b))
                self.ends.extend(range(a + 1, b + 1))
            else:
                self.starts.extend([a] * len(token))
                self.ends.extend([b] * len(token))

    def handle_data(self, data):
        start = self._offset()
        self._append(data, start, start + len(data), True)

    def _entity(self, entity):
        start = self._offset()
        end = start + len(entity)
        if self.original[end:end + 1] == ";":
            end += 1
        self._append(unescape(self.original[start:end]), start, end, False)

    def handle_entityref(self, name):
        self._entity("&" + name)

    def handle_charref(self, name):
        self._entity("&#" + name)

    def original_span(self, start, end):
        return self.starts[start], self.ends[end - 1]


def visible_html(source: str):
    prefix = source[:32768]
    root = HTML_ROOT.search(prefix)
    if root and prefix.lstrip().startswith("<"):
        return VisibleText(source, root.start())
    if HTML_FRAGMENT.match(prefix):
        return VisibleText(source, 0)
    return None
