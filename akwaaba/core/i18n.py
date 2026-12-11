"""Offline UI translation on top of standard gettext files.

* Translations live in ordinary gettext catalogs: `locale/<lang>/LC_MESSAGES/django.po` (edit these) compiled to `django.mo`
  (`manage.py i18n_compile`, no GNU gettext needed). The English text is the msgid, so any translator tool (Poedit, Weblate, Crowdin…) works.
* New code can use Django's normal `{% trans %}` / `gettext()` – the same catalogs serve it, in the request's language.
* Existing templates keep plain English text: pages are translated on the server as they are sent (this module), so it needs no
  internet, no JavaScript and no external API. Anything without a translation simply stays in English.
* Each organization can override any string from Administration → Languages (stored in the database, layered on top of the catalogs).
* Languages are chosen per user (cookie + saved on the user) and fall back to the browser language, then English.
"""
import gettext as _gettext
import html
import re
import threading
from functools import lru_cache
from pathlib import Path

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone, translation
from django.utils.cache import patch_vary_headers

from config.version import BUILD, VERSION

COOKIE = "akwaaba_lang"
# code, English name, native name, direction, status
LANGS = [
    ("en", "English", "English", "ltr", "stable"),
    ("fr", "French", "Français", "ltr", "stable"),
    ("ar", "Arabic", "العربية", "rtl", "stable"),
    ("ha", "Hausa", "Hausa", "ltr", "stable"),
    ("tw", "Twi (Akan)", "Twi", "ltr", "beta"),
    ("ee", "Ewe", "Eʋegbe", "ltr", "beta"),
    ("gaa", "Ga", "Gã", "ltr", "starter"),
]
CODES = [l[0] for l in LANGS]
INFO = {l[0]: {"code": l[0], "name": l[1], "local": l[2], "dir": l[3], "status": l[4]} for l in LANGS}
ALIASES = {"ak": "tw", "fat": "tw", "ewe": "ee", "gaa": "gaa", "hau": "ha"}

_state = threading.local()
POT_PATH = Path(settings.BASE_DIR) / "locale" / "django.pot"


def locale_dir(lang):
    return Path(settings.BASE_DIR) / "locale" / lang / "LC_MESSAGES"


@lru_cache(maxsize=1)
def _master_cached(mtime):
    import polib
    return [e.msgid for e in polib.pofile(str(POT_PATH)) if e.msgid]


def master_strings():
    """Every translatable English string (the msgids of locale/django.pot) – what Administration → Languages lists."""
    try:
        return list(_master_cached(POT_PATH.stat().st_mtime_ns))
    except OSError:
        return []


_base_cache = {}


def base_table(lang):
    """{english: translation} from the compiled gettext catalog (`django.mo`) – reloaded automatically when the file changes."""
    mo = locale_dir(lang) / "django.mo"
    try:
        mtime = mo.stat().st_mtime_ns
    except OSError:
        return {}
    hit = _base_cache.get(lang)
    if hit and hit[0] == mtime:
        return hit[1]
    with open(mo, "rb") as fh:
        cat = _gettext.GNUTranslations(fh)._catalog
    table = {k: v for k, v in cat.items() if isinstance(k, str) and k and isinstance(v, str) and v}
    _base_cache[lang] = (mtime, table)
    return table


def base_text(lang, src):
    """The built-in (non-overridden) translation of one string, or ''."""
    return base_table(lang).get(src, "")


def _static_js_keys():
    return ["Too weak", "Weak", "Fair", "Good", "Strong", "8+ characters", "Upper & lowercase", "A number", "A symbol", "Saving…",
            "Could not load this form.", "Not allowed", "Close", "Your cart is empty"]


def js_keys():
    """Every string passed to T('…') in the bundled JavaScript (so the browser gets just those translations)."""
    found = _static_js_keys()
    for f in (Path(settings.BASE_DIR) / "static" / "js").glob("*.js"):
        found += [m.group(2).replace("\\'", "'") for m in re.finditer(r"""T\((['"])((?:\\.|(?!\1).)*)\1\)""", f.read_text(encoding="utf-8"))]
    return sorted(set(found))


JS_KEYS = js_keys()


def _cache_key(org_id, lang):
    return f"i18n:{org_id or 0}:{lang}"


def get_table(lang, org_id=None):
    """{english: translation} for a language, with organization overrides on top."""
    if lang == "en":
        return {}
    key = _cache_key(org_id, lang)
    table = cache.get(key)
    if table is None:
        table = dict(base_table(lang))
        if org_id:
            from .models import Translation
            table.update({t.source: t.text for t in Translation.objects.filter(organization_id=org_id, language=lang)})
        cache.set(key, table, 300)
    return table


def clear_cache(org_id, lang):
    cache.delete(_cache_key(org_id, lang))


def tr_fmt(template, **params):
    """Translate an English template and fill its {placeholders} (keeps messages translatable even when they contain names/numbers)."""
    try:
        return tr(template).format(**params)
    except (KeyError, IndexError, ValueError):
        return template.format(**params) if params else template


def tr(text):
    """Translate a server-side message with the active request's language (used by JSON responses)."""
    table = getattr(_state, "table", None)
    return table.get(text, text) if table else text


# ------------------------------------------------------------------ HTML translation
_SKIP = re.compile(r"(<script\b.*?</script>|<style\b.*?</style>|<textarea\b.*?</textarea>)", re.S | re.I)
_TEXT = re.compile(r">([^<>]+)<")
_ATTR = re.compile(r'\b(placeholder|title|aria-label|alt|data-confirm)="([^"]*)"')
_WS = re.compile(r"\s+")
_HAS_LETTER = re.compile(r"[^\W\d_]")


def _lookup(table, raw):
    norm = _WS.sub(" ", html.unescape(raw)).strip()
    if norm in table:
        return table[norm]
    if norm.endswith(" *") and norm[:-2] in table:                      # required-field marker: "Amount *"
        return table[norm[:-2]] + " *"
    if norm.startswith("All ") and "All" in table and norm[4:] in table:   # filter placeholders: "All Status"
        return f"{table['All']} {table[norm[4:]]}"
    if " · " in norm:                                  # "Dashboard · Akwaaba AI", "Revenue · Mar 2026" …
        parts = norm.split(" · ")
        done = [table.get(p, p) for p in parts]
        if done != parts:
            return " · ".join(done)
    return None


def translate_html(markup, table):
    if not table:
        return markup
    parts = _SKIP.split(markup)

    def text(m):
        raw = m.group(1)
        hit = _lookup(table, raw)
        if hit is None:
            return m.group(0)
        lead = raw[: len(raw) - len(raw.lstrip())]
        trail = raw[len(raw.rstrip()):]
        return f">{lead}{html.escape(hit, quote=False)}{trail}<"

    def attr(m):
        hit = _lookup(table, m.group(2))
        return m.group(0) if hit is None else f'{m.group(1)}="{html.escape(hit, quote=True)}"'

    for i in range(0, len(parts), 2):                  # even indexes = markup outside script/style/textarea
        parts[i] = _TEXT.sub(text, _ATTR.sub(attr, parts[i]))
    return "".join(parts)


def extract_strings(markup):
    """Visible text + translatable attributes of a page (used by `manage.py i18n_scan`)."""
    found = set()
    for chunk in _SKIP.split(markup)[::2]:
        for m in _TEXT.finditer(chunk):
            t = _WS.sub(" ", html.unescape(m.group(1))).strip()
            if t and _HAS_LETTER.search(t):
                found.add(t)
        for m in _ATTR.finditer(chunk):
            t = _WS.sub(" ", html.unescape(m.group(2))).strip()
            if t and _HAS_LETTER.search(t):
                found.add(t)
    return found


# ------------------------------------------------------------------ language selection
def pick_language(request):
    c = request.COOKIES.get(COOKIE)
    if c in CODES:
        return c
    u = getattr(request, "user", None)
    if u is not None and u.is_authenticated and getattr(u, "language", "") in CODES:
        return u.language
    for part in request.META.get("HTTP_ACCEPT_LANGUAGE", "").split(","):
        code = part.split(";")[0].strip().lower()
        for cand in (code, code[:2], code[:3]):
            cand = ALIASES.get(cand, cand)
            if cand in CODES:
                return cand
    return "en"


class LanguageMiddleware:
    """Activates the language for the request and translates the finished HTML page."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        lang = pick_language(request)
        org = getattr(request, "org", None)
        request.lang = lang
        _state.table = get_table(lang, org.pk if org else None) if lang != "en" else None
        translation.activate(lang)            # real gettext language: {% trans %} / gettext() in new code use the same catalogs
        try:
            response = self.get_response(request)
        finally:
            translation.deactivate()
        try:
            patch_vary_headers(response, ["Cookie", "Accept-Language"])
            response["Content-Language"] = lang
            ctype = response.get("Content-Type", "")
            if (_state.table and ctype.startswith("text/html") and not getattr(response, "streaming", False)
                    and response.status_code != 204):
                response.content = translate_html(response.content.decode(response.charset or "utf-8"), _state.table).encode(
                    response.charset or "utf-8")
        finally:
            _state.table = None
        return response


def context(request):
    lang = getattr(request, "lang", "en")
    table = get_table(lang, request.org.pk if getattr(request, "org", None) else None) if lang != "en" else {}
    return {
        "LANG": INFO[lang], "LANGS": [INFO[c] for c in CODES],
        "APP": {"version": VERSION, "build": BUILD, "year": timezone.now().year},
        "js_i18n": {k: table[k] for k in JS_KEYS if k in table},
    }
