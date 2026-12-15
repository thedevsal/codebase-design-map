"""Web: routes declared by decorators, and the pages, scripts and styles that reference files or routes."""
import ast
import re

from cdmap.channels.base import Channel, register
from cdmap.channels.python import parse
from cdmap.evidence import Evidence

ROUTE_DECORATORS = {"route", "get", "post", "put", "patch", "delete", "api_route", "websocket"}
HTML_COMMENT = re.compile(r"<!--.*?-->", re.S)
BLOCK_COMMENT = re.compile(r"/\*.*?\*/", re.S)
LINE_COMMENT = re.compile(r"(?<![:\"'\\])//[^\n]*")
HTML_ATTR = re.compile(r"""\b(?:src|href|action|data-src|data-url|hx-get|hx-post)\s*=\s*["']([^"']+)["']""", re.I)
JS_STRING = re.compile(r"""["'`]([^"'`\n]+)["'`]""")
CSS_URL = re.compile(r"""url\(\s*["']?([^"')]+)["']?\s*\)|@import\s+["']([^"']+)["']""")


def blank(match):
    """Replace a comment with as many newlines as it had, so line numbers stay right."""
    return "\n" * match.group(0).count("\n")


def routes(project):
    """{route regex: (file, line, path)} from @app.route("/x")-style decorators."""
    table = {}
    for rel in project.sources:
        if not rel.endswith(".py"):
            continue
        tree = parse(project, rel)
        if tree is None:
            continue
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for dec in node.decorator_list:
                if not (isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute)):
                    continue
                if dec.func.attr not in ROUTE_DECORATORS or not dec.args:
                    continue
                arg = dec.args[0]
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str) and arg.value.startswith("/"):
                    rx = re.sub(r"<[^>]+>|\{[^}]+\}", "[^/]+", re.escape(arg.value).replace(r"\<", "<").replace(r"\>", ">")
                                .replace(r"\{", "{").replace(r"\}", "}"))
                    table[re.compile(rx + r"/?$")] = (rel, dec.lineno, arg.value)
    return table


def match_route(table, url):
    url = url.split("?")[0].split("#")[0]
    if "${" in url:
        url = url.split("${")[0] + "x"
    for rx, hit in table.items():
        if rx.match(url):
            return hit
    return None


@register
class Web(Channel):
    name = "web"
    help = "HTML src/href/action, JS imports and URL strings, CSS url(); a URL that matches a route links to its handler"

    def collect(self, project):
        table = routes(project)
        for rel in project.sources:
            if rel.endswith(".html"):
                text = HTML_COMMENT.sub(blank, project.read(rel))
                refs = HTML_ATTR.finditer(text)
                refs = [(m.start(), m.group(1)) for m in refs]
                refs += [(m.start(), m.group(1)) for m in JS_STRING.finditer(_scripts(text))]
            elif rel.endswith((".js", ".mjs")):
                text = LINE_COMMENT.sub("", BLOCK_COMMENT.sub(blank, project.read(rel)))
                refs = [(m.start(), m.group(1)) for m in JS_STRING.finditer(text)]
            elif rel.endswith(".css"):
                text = BLOCK_COMMENT.sub(blank, project.read(rel))
                refs = [(m.start(), m.group(1) or m.group(2)) for m in CSS_URL.finditer(text)]
            else:
                continue
            seen = set()
            for pos, value in refs:
                line = text.count("\n", 0, pos) + 1
                hits = []
                if value.startswith(("/", "./", "../")) or "." in value.rsplit("/", 1)[-1]:
                    hits = [(t, value) for t in project.name_targets(value, rel)]
                if not hits and value.startswith("/"):
                    route = match_route(table, value)
                    if route:
                        hits = [(route[0], f"{value} -> route {route[2]} ({route[0]}:{route[1]})")]
                for t, detail in hits:
                    if t != rel and (t, line) not in seen:
                        seen.add((t, line))
                        yield Evidence(t, self.name, "edge", rel, line, detail)


def _scripts(html):
    """Inline <script> bodies with their offsets kept (everything else blanked)."""
    out = [" "] * len(html)
    for m in re.finditer(r"<script\b[^>]*>(.*?)</script>", html, re.S | re.I):
        spaces = lambda c: " " * len(c.group(0))  # noqa: E731
        body = LINE_COMMENT.sub(spaces, BLOCK_COMMENT.sub(spaces, m.group(1)))
        out[m.start(1): m.start(1) + len(body)] = body
    return "".join(out)
