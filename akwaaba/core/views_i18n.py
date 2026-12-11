import json

from django.contrib import messages
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from accounts.permissions import require
from config.version import BUILD, VERSION

from . import i18n, locale_tools
from .models import Translation


def version(request):
    return JsonResponse({"name": "Akwaaba AI", "version": VERSION, "build": BUILD, "languages": i18n.CODES})


@require_POST
def set_language(request):
    lang = request.POST.get("lang")
    if lang not in i18n.CODES:
        lang = "en"
    target = request.POST.get("next") or request.META.get("HTTP_REFERER") or "/"
    if not url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        target = "/"
    resp = redirect(target)
    resp.set_cookie(i18n.COOKIE, lang, max_age=365 * 24 * 3600, samesite="Lax", secure=request.is_secure())
    if request.user.is_authenticated:
        request.user.language = lang
        request.user.save(update_fields=["language"])
    return resp


def _progress(org, lang, master):
    over = set(Translation.objects.filter(organization=org, language=lang).values_list("source", flat=True))
    base = i18n.base_table(lang)
    done = sum(1 for s in master if base.get(s) or s in over)
    return done, len(master)


@require("organization", "manage")
def languages(request):
    org, master = request.org, i18n.master_strings()
    lang = request.GET.get("lang", "fr")
    if lang not in i18n.CODES or lang == "en":
        lang = "fr"
    q, only_missing = request.GET.get("q", "").strip().lower(), request.GET.get("missing") == "1"
    overrides = {t.source: t.text for t in Translation.objects.filter(organization=org, language=lang)}
    rows = []
    for src in master:
        base = i18n.base_text(lang, src)
        cur = overrides.get(src) or base
        status = "custom" if src in overrides else "default" if base else "missing"
        if (q and q not in (src + " " + cur).lower()) or (only_missing and status != "missing"):
            continue
        rows.append({"src": src, "text": cur, "status": status, "base": base})
    tabs = []
    for code in i18n.CODES[1:]:
        d, t = _progress(org, code, master)
        tabs.append({**i18n.INFO[code], "pct": round(d / t * 100) if t else 0, "active": code == lang})
    d, t = _progress(org, lang, master)
    return render(request, "core/languages.html", {"rows": rows, "tabs": tabs, "cur": i18n.INFO[lang], "done": d, "total": t,
                                                   "pct": round(d / t * 100) if t else 0, "q": request.GET.get("q", ""), "missing": only_missing})


@require("organization", "manage")
@require_POST
def translation_save(request):
    lang, src, text = request.POST.get("lang"), request.POST.get("source", ""), request.POST.get("text", "").strip()
    if lang not in i18n.CODES or lang == "en" or src not in set(i18n.master_strings()) or len(text) > 500:
        return JsonResponse({"ok": False, "message": "Invalid translation."}, status=400)
    base = i18n.base_text(lang, src)
    if not text or text == base:
        Translation.objects.filter(organization=request.org, language=lang, source=src).delete()
        state = "default" if base else "missing"
    else:
        Translation.objects.update_or_create(organization=request.org, language=lang, source=src, defaults={"text": text})
        state = "custom"
    i18n.clear_cache(request.org.pk, lang)
    return JsonResponse({"ok": True, "message": "Saved.", "state": state})


@require("organization", "manage")
def translation_export(request):
    lang = request.GET.get("lang", "fr")
    if lang not in i18n.CODES or lang == "en":
        lang = "fr"
    table = i18n.get_table(lang, request.org.pk)
    if request.GET.get("format") == "po":          # standard gettext file for translators (Poedit, Weblate, …)
        resp = HttpResponse(locale_tools.export_po(lang, table), content_type="text/x-gettext-translation; charset=utf-8")
        resp["Content-Disposition"] = f'attachment; filename="akwaaba-{lang}.po"'
        return resp
    data = {s: table.get(s, "") for s in i18n.master_strings()}
    resp = HttpResponse(json.dumps(data, ensure_ascii=False, indent=1), content_type="application/json; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="akwaaba-{lang}.json"'
    return resp


@require("organization", "manage")
@require_POST
def translation_import(request):
    lang, f = request.POST.get("lang", ""), request.FILES.get("file")
    if lang not in i18n.CODES or lang == "en" or not f:
        messages.error(request, "Choose a language and a .po or JSON file.")
        return redirect("core:languages")
    try:
        raw = f.read().decode("utf-8")
        data = locale_tools.read_po_text(raw) if f.name.lower().endswith(".po") else json.loads(raw)
        assert isinstance(data, dict)
    except (ValueError, AssertionError, UnicodeDecodeError, OSError, IOError):
        messages.error(request, "That file isn't a valid translation file (.po or JSON).")
        return redirect(f"/languages/?lang={lang}")
    master, n = set(i18n.master_strings()), 0
    for src, text in data.items():
        text = str(text).strip()
        if src in master and text and text != i18n.base_text(lang, src) and len(text) <= 500:
            Translation.objects.update_or_create(organization=request.org, language=lang, source=src, defaults={"text": text})
            n += 1
    i18n.clear_cache(request.org.pk, lang)
    messages.success(request, f"Imported {n} translations.")
    return redirect(f"/languages/?lang={lang}")
