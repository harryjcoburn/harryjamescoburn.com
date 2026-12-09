#!/usr/bin/env python3
"""Build harryjamescoburn.com.

Pages are hand-written HTML in source/ (index, work, about) with a shared stylesheet,
source/site.css. This script fills in the shared parts (head, nav, closing band, footer),
the booking link and prices from site.json, adds structured data for search and AI
assistants, and writes the finished site to dist/.

    python3 tools/build.py

Prints a checklist of anything still open before go-live.
"""
import json
import base64, hashlib, re
import shutil
import sys
from datetime import date
from html import escape, unescape
from pathlib import Path

from brand import mark as brand_mark
from substack import posts as substack_posts
import packs as packs_mod
import icons as icons_mod

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "source"
DIST = ROOT / "dist"
CFG = json.loads((ROOT / "site.json").read_text())
BASE = f"https://{CFG['domain']}/"
THEME = "#10372A"

UNUSED_ASSETS = ("banners", "tsb.svg", "british-army.svg", "wheely.svg", "adventure-peak.jpg", "adventure-hike.jpg", "SOURCES.md", "*.txt")

PAGES = {
    'index.html': ('Harry James Coburn | Sales and GTM adviser for Series A–C CEOs',
        'A sales engine you can trust. AI buys the time, people earn the trust. Sales and GTM for Series A to C CEOs.'),
    'work.html': ('Sales turnaround case studies: UXCam, Arbonics, Wheely, Pronto | Harry James Coburn',
        'How Harry James Coburn rebuilt and scaled B2B sales at UXCam, Arbonics, Wheely and Pronto: the problem, what he did and the results.'),
    'services.html': ('GTM consulting and fractional Head of Sales | Harry James Coburn',
        "GTM Teardown from €2,500, a GTM Diagnostic that finds 3x its fee or you don't pay, and a Commercial Systems Build. For Series A–C CEOs."),
    'scorecard.html': ('Free sales engine scorecard: score your GTM in 2 minutes | Harry James Coburn',
        'Seven questions, one per layer of the Coburn Commercial Engine. Get your score out of 5 and your three first moves. Free, 2 minutes.'),
    'ideas.html': ('Ideas on sales, GTM and AI | Harry James Coburn',
        'Harry James Coburn on commercial strategy, selling principles and how AI is changing go-to-market for B2B companies.'),
    'engine.html': ('The Coburn Commercial Engine: a sales growth framework | Harry James Coburn',
        'Five levers, seven layers, 28 focus areas. How Harry James Coburn diagnoses, fixes and scales how B2B companies win and keep customers.'),
    'faq.html': ('FAQ: GTM consulting, sales diagnostics and AI in sales | Harry James Coburn',
        'What a GTM Teardown and Diagnostic are, what they cost, who Harry James Coburn works with, and how AI is changing B2B sales.'),
    'speaking.html': ('Speaker on sales, GTM and AI | Harry James Coburn',
        'Book Harry James Coburn for a talk, podcast or VC portfolio workshop on go-to-market, sales leadership and AI agents in sales.'),
    'ai.html': ('AI in sales: agents and free prompts | Harry James Coburn',
        'The inbound and outbound AI agents Harry James Coburn has built, and a free sales prompt library for every layer of the engine.'),
    'apply.html': ('Apply for a GTM Diagnostic | Harry James Coburn',
        'Six quick questions. If it looks like a fit, book a 30-minute call straight away. At least 3x the fee in revenue found, or you don\'t pay.'),
    'contact.html': ('Contact Harry James Coburn',
        'Book a 30-minute call, message on WhatsApp or email Harry James Coburn about your sales engine, a role or a talk.'),
    'portfolio.html': ('Sales support for VC portfolios | Harry James Coburn',
        'A portfolio workshop, monthly founder office hours and a 2-week sales health check for Series A to C companies. Built for investors and platform teams.'),
    'about.html': ('About Harry James Coburn: sales leader and GTM adviser, Berlin',
        'From IBM, Credit Suisse and Lloyds Banking Group to Head of Sales at four growth companies. Now a GTM adviser based in Berlin.'),
}

# Articles: each answers one question a founder searches for. (title, description, published, headline)
ARTICLES = {
    'why-sales-stalls-after-a-raise.html': ('Why sales stalls after a raise, and what to fix first | Harry James Coburn',
        'Why sales growth stalls after a Series A or B raise, what it looked like at UXCam and Arbonics, and three questions to find where your engine is stuck.',
        '2026-12-09', 'Why sales stalls after a raise, and what to fix first'),
    'b2b-sales-cycle-length.html': ('How long should a B2B sales cycle be? From 75 to 16 days | Harry James Coburn',
        'How long a B2B sales cycle should be, why it matters, and how Arbonics cut its average sales cycle from 75 to 16 days by taking risk away from the buyer.',
        '2026-12-09', 'How long should a B2B sales cycle be? How we cut ours from 75 to 16 days'),
    'ai-in-sales-human-touch.html': ('How to use AI in sales without losing the human touch | Harry James Coburn',
        'Where AI belongs in a B2B sales team, the 95% rule for trusting an agent, and how UXCam cut first reply from a day to 5 minutes with a person approving every message.',
        '2026-12-09', 'How to use AI in sales without losing the human touch'),
}
for _n, _v in ARTICLES.items():
    PAGES[_n] = _v[:2]

# Pages that build and can be shared by link, but stay out of the nav and the sitemap.
QUIET = {"portfolio.html"}

POSTS = substack_posts()
import os


def linkedin_posts():
    """LinkedIn posts from data/linkedin.json, shown once their date has arrived (Berlin time)."""
    f = ROOT / "data" / "linkedin.json"
    if not f.exists():
        return []
    from datetime import datetime, timezone, timedelta
    today = (datetime.now(timezone.utc) + timedelta(hours=1)).date().isoformat()
    items = [x for x in json.loads(f.read_text()) if x.get("date", "9999") <= today]
    return sorted(items, key=lambda x: x["date"], reverse=True)


LI = linkedin_posts()
# Pages kept off the live site until approved (site.json "hold_pages"); PREVIEW=1 builds them anyway.
HOLD = set() if os.environ.get("PREVIEW") else set(CFG.get("hold_pages", []))

OFFER_DESC = {"GTM Teardown": "One week, outside-in review of site, pricing, pitch and funnel, then 90 minutes together: three fixes ranked, or you don't pay.",
              "GTM Diagnostic": "Two to three weeks: team interviews, CRM and call review, all 28 focus areas scored. At least 3x the fee in revenue found, or you don't pay.",
              "Commercial Systems Build": "Eight to twelve weeks: ICP, messaging, pricing, inbound and outbound with AI workflows, CRM and forecasting, built with the team and handed over.",
              "Fractional Head of Sales": "Runs the sales motion and team for three to six months while you hire a permanent leader.",
              "Advisor": "An ongoing sounding board for the founder on commercial decisions."}
OFFERS = ["GTM Teardown", "GTM Diagnostic", "Commercial Systems Build", "Fractional Head of Sales", "Advisor"]

warnings = []


def booking():
    b = CFG["booking_url"].strip()
    if not b:
        warnings.append("No booking link yet: buttons open an email instead.")
        return f"mailto:{CFG['email']}?subject=Intro%20call"
    return b


def nav(current):
    def link(href, label):
        cur = ' aria-current="page"' if href == current else ""
        return f'<a href="{href}"{cur}>{label}</a>'
    home = "" if current == "index.html" else "./"
    items = (f'{link("services.html", "Services")}{link("work.html", "Work")}{link("engine.html", "The Engine")}'
             f'{link("ideas.html", "Ideas")}{link("ai.html", "AI") if "ai.html" not in HOLD else ""}{link("writing.html", "Writing") if (POSTS or LI) else ""}{link("about.html", "About")}{link("contact.html", "Contact")}')
    mobile = (f'<details class="mnav"><summary aria-label="Menu"><span class="bars" aria-hidden="true"><i></i><i></i><i></i></span><span class="lbl">Menu</span></summary>'
              f'<div class="mnav-panel">{items}{link("scorecard.html", "Free scorecard")}</div></details>')
    return (f'<nav class="nav" aria-label="Main"><a class="name" href="./" aria-label="Harry James Coburn, home">{MARK}<span>Harry James Coburn</span></a>'
            f'<span class="links">{items}{mobile}'
            f'<a class="btn" href="apply.html">Apply</a></span></nav>')


CLOSE = """<section class="close" aria-labelledby="h-close"><div class="wrap inner">
  <div class="mono">AI buys the time, people earn the trust.</div>
  <h2 id="h-close">Tell me where your sales are <em>stuck.</em></h2>
  <p>Apply in one minute. If it's a fit, you book a call straight away and leave with at least one thing to fix this month, whether we work together or not.</p>
  <div class="cta"><a class="btn" href="apply.html">Apply for a Diagnostic <span class="arr">→</span></a><a class="ghost" href="scorecard.html">Or score your engine, free</a></div>
  <div class="alt"><a href="{{BOOK}}">Book an intro call</a><a href="contact.html">Send a message</a><!-- WA --><a href="https://wa.me/{{WA}}?text=Hi%20Harry%2C%20I%20found%20you%20on%20harryjamescoburn.com" data-umami-event="WhatsApp">WhatsApp me</a><!-- /WA --><a href="speaking.html">Invite me to speak or on a podcast</a></div>
  {{FOLLOW}}
</div></section>"""

LI_SVG = '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" focusable="false"><path fill="currentColor" d="M4.98 3.5a2.5 2.5 0 1 1 0 5 2.5 2.5 0 0 1 0-5zM3 9.5h4V21H3zM9.5 9.5h3.8v1.6h.05c.53-1 1.83-2.05 3.77-2.05 4.03 0 4.78 2.65 4.78 6.1V21h-4v-5.1c0-1.22-.02-2.79-1.7-2.79-1.7 0-1.96 1.33-1.96 2.7V21h-4z"/></svg>'
X_SVG = '<svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" focusable="false"><path fill="currentColor" d="M17.75 3h3.07l-6.7 7.66L22 21h-6.17l-4.83-6.32L5.47 21H2.4l7.17-8.2L2 3h6.33l4.37 5.78zm-1.08 16.2h1.7L7.4 4.73H5.58z"/></svg>'


def follow(cls="follow"):
    return (f'<div class="{cls}"><span class="mono">Follow along</span>'
            f'<a href="{escape(CFG["linkedin"])}" data-umami-event="Follow LinkedIn">{LI_SVG}<span>LinkedIn</span></a>'
            f'<a href="{escape(CFG["x"])}" data-umami-event="Follow X">{X_SVG}<span>X</span></a>'
            f'<a href="https://harryjamescoburn.substack.com" data-umami-event="Follow newsletter"><span>Newsletter</span></a></div>')


def byline(name):
    import datetime
    d = datetime.date.fromisoformat(ARTICLES[name][2])
    return (f'<p class="byline">By <a href="about.html">Harry James Coburn</a> · Berlin · {d.day} {d:%B %Y}</p>'
            + follow("follow follow-top"))


ARTICLE_CTA = """<aside class="article-cta" aria-label="Next step">
  <div class="label mono">Where does your engine stand?</div>
  <h2>Score your sales engine <em>in 2 minutes.</em></h2>
  <p>Seven questions, one per layer of the engine. You get your score out of 5 and your three first moves, free.</p>
  <div class="cta"><a class="btn" href="scorecard.html">Take the scorecard <span class="arr">→</span></a><a class="ghost" href="work.html">Or read the case studies</a></div>
</aside>
<section class="more-reading" aria-label="More to read"><div class="label mono">More to read</div><ul class="reading">{{READING}}</ul></section>"""


def reading(current):
    return "".join(f'<li><a href="{n}">{escape(v[3])} <span class="arr">→</span></a></li>' for n, v in ARTICLES.items() if n != current)


def article_ld(name):
    title, desc, pub, headline = ARTICLES[name]
    data = {"@context": "https://schema.org", "@type": "Article", "headline": headline, "description": desc,
            "datePublished": pub, "dateModified": pub, "url": BASE + name, "mainEntityOfPage": BASE + name,
            "image": BASE + "assets/og-image.jpg", "inLanguage": "en-GB",
            "author": {"@type": "Person", "@id": BASE + "#person", "name": "Harry James Coburn", "url": BASE + "about.html",
                       "sameAs": [CFG["linkedin"], CFG["x"]]},
            "publisher": {"@type": "Person", "@id": BASE + "#person", "name": "Harry James Coburn"}}
    return f'<script type="application/ld+json">{json.dumps(data, ensure_ascii=False)}</script>\n'

NEWSLETTER = """<section class="sec news" id="newsletter" aria-labelledby="h-news">
  <div class="news-copy">
    <div class="label mono">Newsletter · Free</div>
    <h2 id="h-news">The AI Go-to-Market <em>Formula.</em></h2>
    <p>One lever or one AI workflow per issue, what I'd change this month, and what happened when real companies did it. Short, practical, no hype.</p>
  </div>
  <div class="news-box"><iframe src="https://harryjamescoburn.substack.com/embed" title="Subscribe to The AI Go-to-Market Formula" width="480" height="200" loading="lazy" frameborder="0" scrolling="no"></iframe><a class="small-note" href="https://harryjamescoburn.substack.com" target="_blank" rel="noopener">Read it on Substack</a></div>
</section>"""

FOOTER = """<footer><div class="wrap">
  <span class="sign">{mark}<span>© {year} Harry James Coburn · Berlin · London</span></span>
  <nav aria-label="Footer"><a href="./#offers">Offers</a><a href="faq.html">FAQ</a><a href="speaking.html">Speaking</a><a href="https://harryjamescoburn.substack.com" target="_blank" rel="noopener">Newsletter</a><a href="{linkedin}" target="_blank" rel="noopener">LinkedIn</a><a href="{x}" target="_blank" rel="noopener">X</a><a href="{company}" target="_blank" rel="noopener">Company page</a><a href="mailto:{email}">Email</a><a href="impressum.html">Impressum</a><a href="privacy.html">Privacy</a></nav>
</div></footer>"""


def head(title, desc, path, extra=""):
    url = BASE + ("" if path == "index.html" else path)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<meta name="description" content="{escape(desc)}">
<link rel="canonical" href="{url}">
<meta name="theme-color" content="{THEME}">
<link rel="icon" href="favicon.ico?v=2" sizes="48x48">
<link rel="icon" href="favicon.svg?v=2" type="image/svg+xml">
<link rel="icon" href="icon-192.png?v=2" type="image/png" sizes="192x192">
<link rel="apple-touch-icon" href="apple-touch-icon.png?v=2">
<script defer src="https://cloud.umami.is/script.js" data-website-id="e4b96f89-c3cd-4f41-be42-e9db07deec39" data-domains="harryjamescoburn.com"></script>
<script>document.addEventListener('DOMContentLoaded',function(){{document.querySelectorAll('a[href*="cal.com"]').forEach(function(a){{a.setAttribute('data-umami-event','Book a call')}});document.querySelectorAll('a[href^="mailto:"]').forEach(function(a){{if(!a.hasAttribute('data-umami-event'))a.setAttribute('data-umami-event','Email')}});document.querySelectorAll('a[href$="scorecard.html"]').forEach(function(a){{a.setAttribute('data-umami-event','Open scorecard')}});}});</script>
<script>try{{var q=new URLSearchParams(location.search),u={{}};['utm_source','utm_medium','utm_campaign','utm_content'].forEach(function(k){{if(q.get(k))u[k]=q.get(k)}});if(Object.keys(u).length)sessionStorage.setItem('hjc_utm',JSON.stringify(u));else if(!sessionStorage.getItem('hjc_utm')&&document.referrer&&document.referrer.indexOf(location.host)<0)sessionStorage.setItem('hjc_utm',JSON.stringify({{ref:new URL(document.referrer).hostname}}))}}catch(e){{}}</script>
<meta property="og:type" content="website">
<meta property="og:url" content="{url}">
<meta property="og:title" content="{escape(title)}">
<meta property="og:description" content="{escape(desc)}">
<meta property="og:image" content="{BASE}assets/og-image.jpg?v=4">
<meta name="twitter:card" content="summary_large_image">
<link rel="preload" href="assets/fonts/schibsted-grotesk-latin-wght-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="assets/site.css">
{extra}</head>"""


def clean(t):
    return unescape(re.sub(r"<[^>]+>", "", re.sub(r"<!--.*?-->", "", t, flags=re.S))).strip()


def faq_ld(html):
    return {"@context": "https://schema.org", "@type": "FAQPage",
            "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                           for q, a in faq_entries(html)]}


def faq_entries(html):
    items = re.findall(r'<details class="faq-item"[^>]*>\s*<summary>(.*?)</summary>\s*<div class="faq-a">(.*?)</div>\s*</details>',
                       html, flags=re.S)
    if not items or len(items) != html.count('class="faq-item"'):
        sys.exit("FAQ items could not all be read for the structured data; check their markup.")
    return [(clean(q), clean(a)) for q, a in items]


def jsonld(html, name="index.html"):
    person = {
        "@type": "Person", "@id": BASE + "#person", "name": "Harry James Coburn",
        "jobTitle": "Sales and go-to-market (GTM) adviser, fractional Head of Sales",
        "description": ("Berlin-based sales and go-to-market adviser for CEOs of Series A to C tech companies. "
                        "Builds sales engines CEOs can trust: AI buys the time, people earn the trust. "
                        "Has led sales at UXCam, Arbonics, Wheely and Pronto, and trained at IBM, Credit Suisse "
                        "and Lloyds Banking Group."),
        "url": BASE, "email": f"mailto:{CFG['email']}", "image": BASE + "assets/photos/hero.jpg",
        "sameAs": [CFG["linkedin"], CFG["x"], "https://www.linkedin.com/company/harryjamescoburn/", "https://harryjamescoburn.substack.com"], "nationality": "British",
        "homeLocation": {"@type": "Place", "name": "Berlin, Germany"},
        "address": {"@type": "PostalAddress", "addressLocality": "Berlin", "addressCountry": "DE"},
        "alumniOf": [{"@type": "CollegeOrUniversity", "name": "University of Manchester"},
                     {"@type": "CollegeOrUniversity", "name": "University of Melbourne"}],
        "worksFor": {"@id": BASE + "#service"},
        "knowsAbout": ["Go-to-market strategy", "Commercial strategy", "B2B sales", "Sales leadership",
                       "Fractional Head of Sales", "Pricing strategy", "Ideal customer profile (ICP)",
                       "Outbound sales", "Inbound lead conversion", "AI agents in sales", "Sales forecasting",
                       "CRM", "New market and product launches"],
    }
    service = {
        "@type": "ProfessionalService", "@id": BASE + "#service", "name": "Harry James Coburn",
        "description": PAGES["index.html"][1], "url": BASE, "email": CFG["email"],
        "image": BASE + "assets/og-image.jpg", "founder": {"@id": BASE + "#person"},
        "address": {"@type": "PostalAddress", "addressLocality": "Berlin", "addressCountry": "DE"},
        "areaServed": [{"@type": "Country", "name": "United Kingdom"}, {"@type": "Place", "name": "Europe"},
                       {"@type": "Country", "name": "United States"}],
        "hasOfferCatalog": {"@type": "OfferCatalog", "name": "Ways to work together",
                            "itemListElement": [dict({"@type": "Offer", "itemOffered": {"@type": "Service", "name": o, "description": OFFER_DESC.get(o, "")}},
                                                     **({"price": re.sub(r"[^0-9]", "", CFG["prices"].get(o, "")), "priceCurrency": "EUR"} if CFG["prices"].get(o, "").strip() else {}))
                                                for o in OFFERS]},
    }
    faq = {"@type": "FAQPage", "@id": BASE + "#faq",
           "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                          for q, a in (faq_entries(html) if 'class="faq-item"' in html else [])]}
    data = {"@context": "https://schema.org", "@graph": [person, service]}
    if name == "faq.html":
        data = {"@context": "https://schema.org", "@graph": [faq]}
    elif name == "services.html":
        data = {"@context": "https://schema.org", "@graph": [service]}
    elif name == "about.html":
        data = {"@context": "https://schema.org", "@graph": [person]}
    return f'<script type="application/ld+json">{json.dumps(data, ensure_ascii=False)}</script>\n'


# The HJC mark, inline so it takes the text colour; the station dot is coloured in CSS.
MARK = ('<svg class="mark" viewBox="0 0 70 32" width="42" height="19" aria-hidden="true" focusable="false">'
        + brand_mark("currentColor", "none").replace('fill="none"/>', 'class="stn"/>') + "</svg>")


def adventure():
    """Small 'beyond work' photo strip, only if the photos are in assets/photos/."""
    shots = [("adventure-marathon", "Midnight marathon, Arctic Circle, 2022"),
             ("adventure-hac", "Army Reserve: HAC gun salute, London"), ("adventure-kayak", "Kayaking, Antarctica, 2014")]
    have = [(n, c) for n, c in shots if (ROOT / "assets" / "photos" / f"{n}.jpg").exists()]
    if not have:
        return ""
    figs = "".join(f'<figure><img src="assets/photos/{n}.jpg" width="800" height="600" alt="{escape(c)}" loading="lazy">'
                   f'<figcaption>{escape(c)}</figcaption></figure>' for n, c in have)
    return f'<div class="strip">{figs}</div>'


def availability():
    """Rolling availability: always offers next calendar month, so it rolls over on the 1st
    (the daily refresh rebuilds the site). Places default to site.json availability.default_places,
    with optional per-month overrides, e.g. "overrides": {"2026-12": 1}."""
    import datetime, calendar
    cfg = CFG.get("availability", {})
    today = datetime.date.today()
    y, m = (today.year + (today.month == 12), today.month % 12 + 1)
    y2, m2 = (y + (m == 12), m % 12 + 1)
    places = cfg.get("overrides", {}).get(f"{y}-{m:02d}", cfg.get("default_places", 2))
    return {"month": calendar.month_name[m], "next": calendar.month_name[m2], "places": places}


def prices(html):
    def sub(m):
        p = CFG["prices"].get(m.group(1))
        if p is None:
            sys.exit(f"No price entry in site.json for {m.group(1)!r}")
        return escape(p) if p.strip() else "Price on request"
    return re.sub(r"\{\{PRICE:([^}]+)\}\}", sub, html)


def fill(name, html):
    title, desc = PAGES[name]
    extra = ""
    if name == "index.html":
        extra = '<link rel="preload" href="assets/photos/hero.webp" as="image" fetchpriority="high">\n' + jsonld(html)
    if name in ("services.html", "about.html"):
        extra = jsonld(html, name)
    if name in ARTICLES:
        extra = article_ld(name)
        html = html.replace("{{BYLINE}}", byline(name)).replace("{{ARTICLE_CTA}}", ARTICLE_CTA.replace("{{READING}}", reading(name)))
    if name == "faq.html":
        extra = f'<script type="application/ld+json">{json.dumps(faq_ld(html), ensure_ascii=False)}</script>\n'
    html = html.replace("{{HEAD}}", head(title, desc, name, extra))
    html = html.replace("{{NAV}}", nav(name)).replace("{{CLOSE}}", CLOSE.replace("{{FOLLOW}}", follow()))
    html = html.replace("{{FOOTER}}", FOOTER.format(mark=MARK, year=date.today().year, linkedin=escape(CFG["linkedin"]), company=escape(CFG.get("linkedin_company", CFG["linkedin"])),
                                                    x=escape(CFG["x"]), email=CFG["email"]))
    html = html.replace("{{NEWSLETTER}}", NEWSLETTER).replace("{{ADVENTURE}}", adventure())
    hs = CFG.get("hubspot", {})
    html = html.replace("{{HS_PORTAL}}", escape(hs.get("portal", ""))).replace("{{HS_FORM}}", escape(hs.get("form", ""))).replace(
        "{{HS_HOST}}", "api-eu1.hsforms.com" if hs.get("region") == "eu1" else "api.hsforms.com").replace(
        "{{HS_SUB}}", escape(str(hs.get("subscription", "")))).replace("{{REPORT_URL}}", escape(CFG.get("report_endpoint", ""))).replace("{{LINKEDIN_COMPANY}}", escape(CFG.get("linkedin_company", CFG["linkedin"]))).replace("{{LINKEDIN}}", escape(CFG["linkedin"])).replace("{{AGENT_ID}}", escape(CFG.get("voice_agent", "")))
    wa = re.sub(r"\D", "", CFG.get("whatsapp", ""))
    html = re.sub(r"<!-- WA -->(.*?)<!-- /WA -->", (lambda m: m.group(1).replace("{{WA}}", wa)) if wa else "", html, flags=re.S)
    if "{{PACKS_JSON}}" in html:
        pj = {k: {"title": v["title"], "file": v["file"]} for k, v in packs_mod.PACKS.items()}
        pr = [{k: p[k] for k in ("n", "layer", "title", "use", "prompt", "check")} for p in packs_mod.PROMPTS]
        js = lambda o: json.dumps(o, ensure_ascii=False).replace("</", "<\\/")
        html = html.replace("{{PACKS_JSON}}", js(pj)).replace("{{PROMPTS_JSON}}", js(pr))
    if name == "scorecard.html" and not (hs.get("portal") and hs.get("form")):
        warnings.append("Scorecard email report is off: add hubspot.portal and hubspot.form to site.json.")
    html = re.sub(r"\{\{I(s?):([a-z]+)\}\}", lambda m: icons_mod.svg(m.group(2), 'si si-s' if m.group(1) else 'si'), html)
    html = prices(html)
    av = availability()
    html = re.sub(r"\{\{AV:([a-z_]+)\}\}", lambda m: escape(str(av.get(m.group(1), ""))), html)
    book = booking()
    attrs = f'{escape(book)}" target="_blank" rel="noopener' if book.startswith("http") else escape(book)
    html = html.replace('href="{{BOOK}}"', f'href="{attrs}"').replace("{{EMAIL}}", CFG["email"])
    html = html.replace("{{BOOK_URL}}", escape(book))
    html = new_tab(html)
    left = re.findall(r"\{\{[^}]+\}\}", html)
    if left:
        sys.exit(f"{name}: unfilled template holes {sorted(set(left))}")
    checks = re.findall(r"<!-- CHECK: ([^>]+?) -->", html)
    if checks:
        warnings.append(f"{name}: wording still to confirm: {', '.join(checks)}")
    return html


def li_body(text):
    """Turn a post's plain text into paragraphs and lists, with site links clickable."""
    def inline(t):
        t = escape(t)
        return re.sub(r"harryjamescoburn\.com/(\w+)", r'<a href="\1.html">harryjamescoburn.com/\1</a>', t).replace('<a href="ai.html">', '<a href="ai.html">').replace("harryjamescoburn.substack.com", '<a href="https://harryjamescoburn.substack.com" target="_blank" rel="noopener">harryjamescoburn.substack.com</a>')
    out, lst = [], []
    for para in text.split("\n\n"):
        lines = [l for l in para.split("\n") if l.strip()]
        if lines and all(re.match(r"^(\d+\.|-) ", l) for l in lines):
            tag = "ol" if lines[0][0].isdigit() else "ul"
            items = [inline(re.sub(r"^(\d+\.|-) ", "", l)) for l in lines]
            out.append(f"<{tag}>" + "".join(f"<li>{x}</li>" for x in items) + f"</{tag}>")
        elif lines:
            out.append("<p>" + "<br>".join(inline(l) for l in lines) + "</p>")
    return "".join(out)


def writing_html():
    """The Writing page: newsletter issues from the Substack feed, then LinkedIn posts, newest first."""
    cards = []
    for p in POSTS:
        d = f'<span class="mono">{p["date"]:%d %b %Y}</span>' if p["date"] else ""
        img = (f'<img src="{escape(p["img"])}" alt="" loading="lazy" width="640" height="360">' if p["img"] else "")
        cards.append(f'<article class="post"><a href="{escape(p["link"])}" target="_blank" rel="noopener">{img}{d}'
                     f'<h2>{escape(p["title"])}</h2><p>{escape(p["desc"])}</p><span class="ghost">Read on Substack</span></a></article>')
    news = (f'<div class="label mono">Newsletter</div><section class="sec posts" aria-label="Issues">{"".join(cards)}</section>' if cards else "")
    li = []
    for p in LI:
        dt = date.fromisoformat(p["date"])
        url = p.get("url") or CFG["linkedin"].rstrip("/") + "/recent-activity/all/"
        li.append(f'<article class="li-post" id="post-{p["date"]}"><img src="{escape(p["image"])}" alt="{escape(p["title"])}" loading="lazy" width="1080" height="1350">'
                  f'<div class="li-text"><span class="mono">{dt:%d %b %Y} · LinkedIn</span><h2>{escape(p["title"])}</h2>'
                  f'<div class="li-body">{li_body(p["text"])}</div>'
                  f'<a class="ghost" href="{escape(url)}" target="_blank" rel="noopener">Join the conversation on LinkedIn</a></div></article>')
    posts = (f'<div class="label mono" style="margin-top:56px">On LinkedIn</div><section class="sec li-posts" aria-label="LinkedIn posts">{"".join(li)}</section>' if li else "")
    return f"""{{{{HEAD}}}}
<body>
<a class="skip" href="#top">Skip to content</a>
<header class="wrap">{{{{NAV}}}}</header>
<main id="top" class="wrap">
<div class="page-head">
  <div class="label mono">Writing</div>
  <h1>Sales, AI and the <em>formula.</em></h1>
  <p>My weekly newsletter, The AI Go-to-Market Formula, and everything I post on LinkedIn: what usually goes wrong, what I'd change this month, and what happened when real companies did it.</p>
</div>
{news}
{posts}
{{{{NEWSLETTER}}}}
</main>
{{{{CLOSE}}}}
{{{{FOOTER}}}}
</body>
</html>
"""


def simple_page(title, body_html, path):
    book = booking()
    page = head(f"{title} | Harry James Coburn", f"{title} for harryjamescoburn.com", path,
                '<meta name="robots" content="noindex">\n')
    return page + f"""
<body>
<header class="wrap">{nav(path).replace('{{BOOK}}', escape(book))}</header>
<main class="wrap"><div class="page-head"><h1>{title}</h1></div><div class="prose" style="padding-bottom:96px">{body_html}</div></main>
</body>
</html>
"""


def impressum_html():
    i = CFG["impressum"]
    if not (i["street"].strip() and i["city"].strip()):
        warnings.append("Impressum is missing the postal address. German law requires it before go-live.")
    addr = "<br>".join(escape(x) for x in [i["name"], i["street"], i["city"], i["country"]] if x)
    phone = f"<br>Phone: {escape(i['phone'])}" if i["phone"].strip() else ""
    vat = f"<h2>VAT ID</h2><p>{escape(i['vat_id'])}</p>" if i["vat_id"].strip() else ""
    return f"""<p>Information under § 5 DDG (Digitale-Dienste-Gesetz).</p>
<h2>Provider</h2><p>{addr}</p>
<h2>Contact</h2><p>Email: <a href="mailto:{CFG['email']}">{CFG['email']}</a>{phone}</p>
{vat}<h2>Responsible for content</h2><p>{escape(i['name'])}, address as above.</p>"""


def privacy_html():
    i = CFG["impressum"]
    return f"""<p>Last updated {date.today():%d %B %Y}.</p>
<h2>Who is responsible</h2>
<p>{escape(i['name'])}, contact details in the <a href="impressum.html">Impressum</a>. Email: <a href="mailto:{CFG['email']}">{CFG['email']}</a>.</p>
<h2>No cookies, privacy-friendly statistics</h2>
<p>This website sets no cookies and uses no advertising or cross-site tracking. Fonts are served from this website, not from a third party.</p>
<p>To see which pages are read and which links are clicked, I use Umami Cloud (Umami Software, Inc.), a cookieless analytics service. It records the page, the referring site, browser and device type, country and clicks on buttons such as "Book a call", without cookies and without storing your IP address or building a profile of you. The answers you give in the scorecard are not sent. The legal basis is my legitimate interest in understanding how the site is used (Art. 6(1)(f) GDPR). Umami's privacy policy applies.</p>
<h2>Hosting and server logs</h2>
<p>The site is hosted on GitHub Pages (GitHub, Inc., USA). When you visit, GitHub processes technical data such as your IP address, browser and the time of the request, to deliver the site and keep it secure. The legal basis is our legitimate interest in operating a secure website (Art. 6(1)(f) GDPR). See GitHub's privacy statement for details.</p>
<h2>Booking a call</h2>
<p>The “Book a call” buttons take you to my booking page on Cal.com (Cal.com, Inc.). If you book, Cal.com processes the name, email address and answers you enter, adds the meeting to my Google Calendar (Google Ireland Ltd) and creates a Google Meet link. I use them only to hold the call and follow up (Art. 6(1)(b) GDPR). Cal.com's and Google's privacy policies apply to that processing.</p>
<p>The newsletter sign-up box is provided by Substack, Inc. It loads from Substack only on pages that show it. If you subscribe, Substack processes your email address to send you the newsletter, based on your consent (Art. 6(1)(a) GDPR). You can unsubscribe from any issue. Substack's privacy policy applies.</p>
{hubspot_privacy()}<h2>Talking to my AI assistant</h2>\n<p>The AI page has a voice and text assistant provided by ElevenLabs (Eleven Labs Inc.). It only loads when you click to start it. If you use it, ElevenLabs processes your voice or text and records the conversation so I can read it and reply. If you choose to give your name, email and company and agree that I may follow up, they are also saved in HubSpot. The legal basis is your consent (Art. 6(1)(a) GDPR). Please don't share sensitive information. ElevenLabs' privacy policy applies.</p>\n<h2>WhatsApp</h2>
<p>The WhatsApp links only open a chat with my business number. Nothing is sent until you send a message yourself. If you do, WhatsApp (WhatsApp Ireland Ltd, part of Meta) processes it under its own privacy policy, and I use your number and message only to reply (Art. 6(1)(b) and (f) GDPR).</p>
<h2>When you message or email me</h2>
<p>If you use the message form, it sends your name, email, company and message to the same script in my Google Workspace account, which emails it to me and records it in HubSpot. If you contact me by message or email, I use your details only to reply and to discuss working together (Art. 6(1)(b) and (f) GDPR). I keep them only as long as needed for that, or as the law requires.</p>
<h2>Your rights</h2>
<p>You can ask for access to, correction or deletion of your data, restriction of or objection to its processing, and data portability (Art. 15 to 21 GDPR). You can also complain to a data protection authority, such as the Berlin Commissioner for Data Protection and Freedom of Information.</p>"""


def hubspot_privacy():
    hs = CFG.get("hubspot", {})
    if not (hs.get("portal") and hs.get("form")):
        return ""
    return ("<h2>Scorecard report by email</h2>"
            "<p>If you ask for your scorecard report by email, the form sends your first name, email address, company and "
            "scorecard answers to a small script in my Google Workspace account (Google Ireland Ltd), which emails you the report "
            "from my own mailbox and records your details in my CRM, HubSpot (HubSpot, Inc., with data held in the EU). "
            "I use these details to send the report and an occasional follow-up, based on your consent (Art. 6(1)(a) GDPR), "
            "and to discuss working together if you want to. You can withdraw consent or ask me to delete your details at any "
            "time by emailing me. Google's and HubSpot's privacy policies apply.</p>"
            "<p>If you arrived from a tracked link, the form also notes where you came from (for example LinkedIn), "
            "kept only for the length of your visit in your browser's session storage.</p>")


LLMS = """# Harry James Coburn

> Berlin-based commercial strategy and go-to-market (GTM) adviser for CEOs of VC-backed tech companies, Series A to C, across the UK, Europe and the US. Finds the commercial formula (customer, price, pitch, process), builds the sales engine, then uses AI to scale it. Core idea: a sales engine you can trust. AI buys the time, people earn the trust. AI takes the repetitive work around the sale (research, routing, CRM updates, first drafts) so the team spends its time with buyers, where trust is won.

## Track record
- UXCam (AI product analytics, Headline-backed), Head of Sales, 2026: inbound leads becoming sales-qualified from ~25% to ~40%, first reply from about a day to 5 minutes with AI agents.
- Arbonics (forest carbon, Plural-backed), Head of Sales & New Markets, 2024-25: quarterly sales up 37x in nine months, from about EUR 0.1M to EUR 5.4M in estimated contract value; about EUR 10M won in 12 months; sales cycle from 75 to 16 days.
- Wheely (premium chauffeurs, Concentric-backed), Global Head of B2B Sales & Customer Success, 2019-21: B2B revenue grew 912% from the Covid low.
- Pronto (food delivery, Playfair and Seedcamp-backed), Head of B2B Sales & Partnerships, 2015-16: B2B built from zero to 60% of company revenue.
- Earlier: IBM, Credit Suisse, Lloyds Banking Group (helped create TSB Bank).

## Services
- GTM Teardown (from EUR 2,500): 90-minute session on site, pricing, pitch and funnel; at least three fixes or no fee.
- GTM Diagnostic: 2-3 week review of the whole sales engine; 3x the fee in revenue found or no fee; fee credited against a Build within 30 days.
- Commercial Systems Build: 8-12 weeks; ICP, messaging, pricing, AI-assisted inbound and outbound, CRM, forecasting, hiring.
- Fractional Head of Sales and Advisor roles.
- Speaking, podcasts and portfolio workshops.

## Pages
- [Home]({base})
- [Case studies]({base}work.html)
- [Services]({base}services.html)
- [Sales engine scorecard]({base}scorecard.html)
- [The Coburn Commercial Engine]({base}engine.html)
- [Ideas and the state of AI in GTM]({base}ideas.html)
- [AI in sales: what I'm building and a prompt library for sales agents]({base}ai.html)
- [Article: Why sales stalls after a raise, and what to fix first]({base}why-sales-stalls-after-a-raise.html)
- [Article: How long should a B2B sales cycle be? How we cut ours from 75 to 16 days]({base}b2b-sales-cycle-length.html)
- [Article: How to use AI in sales without losing the human touch]({base}ai-in-sales-human-touch.html)
- [About]({base}about.html)
- [Speaking and podcasts]({base}speaking.html)
- [FAQ]({base}faq.html)

## Contact
- Email: {email}
- LinkedIn: {linkedin}
- X: https://x.com/harryjcoburn
- Newsletter: The AI Go-to-Market Formula, https://harryjamescoburn.substack.com
"""


def write_static():
    (DIST / "CNAME").write_text(CFG["domain"] + "\n")
    if CFG.get("indexnow_key"):
        # IndexNow key file: lets the publish workflow tell Bing (and other IndexNow engines) which pages changed.
        (DIST / f"{CFG['indexnow_key']}.txt").write_text(CFG["indexnow_key"])
    (DIST / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {BASE}sitemap.xml\n")
    urls = "".join(f"<url><loc>{BASE}{'' if p == 'index.html' else p}</loc><lastmod>{date.today()}</lastmod></url>\n"
                   for p in PAGES if p not in QUIET)
    (DIST / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n'
                                      '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + "</urlset>\n")
    shutil.copy(ROOT / "assets" / "brand" / "hjc-tile.svg", DIST / "favicon.svg")
    for src, dst in [("favicon.ico", "favicon.ico"), ("apple-touch-icon.png", "apple-touch-icon.png"), ("icon-192.png", "icon-192.png")]:
        shutil.copy(ROOT / "assets" / "brand" / src, DIST / dst)
    (DIST / "404.html").write_text(new_tab(simple_page(
        "Page not found", '<p>That page doesn\'t exist. <a href="./">Back to the home page</a>.</p>', "404.html")))
    (DIST / ".nojekyll").write_text("")
    llms = LLMS.format(base=BASE, email=CFG["email"], linkedin=CFG["linkedin"])
    if "ai.html" in HOLD:
        llms = "\n".join(l for l in llms.split("\n") if "ai.html" not in l)
    if LI:
        llms += "\n## Latest LinkedIn posts\n" + "".join(f"- {p['date']}: {p['title']} ({BASE}writing.html#post-{p['date']})\n" for p in LI[:10])
    if POSTS:
        llms += "\n## Latest newsletter issues\n" + "".join(f"- [{p['title']}]({p['link']})\n" for p in POSTS[:10])
    (DIST / "llms.txt").write_text(llms)



def new_tab(html):
    """Open every external, email, phone and PDF link in a new tab."""
    def fix(m):
        tag = m.group(0)
        href = re.search(r'href="([^"]*)"', tag)
        if not href or "target=" in tag:
            return tag
        h = href.group(1)
        if re.match(r"(https?:|mailto:|tel:)", h) or h.split("#")[0].split("?")[0].endswith(".pdf"):
            return tag[:-1] + ' target="_blank" rel="noopener">'
        return tag
    return secure(re.sub(r"<a\b[^>]*>", fix, html))


def secure(html):
    """Add a Content Security Policy and referrer policy. Inline scripts are allowed only by their hash,
    so a script injected into a page (or a tampered third-party snippet) won't run."""
    hashes = []
    for m in re.finditer(r"<script(?![^>]*\bsrc=)(?![^>]*application/ld\+json)[^>]*>(.*?)</script>", html, flags=re.S):
        digest = base64.b64encode(hashlib.sha256(m.group(1).encode("utf-8")).digest()).decode()
        hashes.append(f"'sha256-{digest}'")
    policy = "; ".join([
        "default-src 'self'",
        "script-src 'self' blob: " + " ".join(sorted(set(hashes))) + " https://cloud.umami.is https://unpkg.com https://*.elevenlabs.io",
        "style-src 'self' 'unsafe-inline'",
        "img-src 'self' data: blob: https:",
        "font-src 'self' data:",
        "media-src 'self' blob: data: https:",
        "connect-src 'self' https: wss:",
        "frame-src https://harryjamescoburn.substack.com https://*.elevenlabs.io https://cal.com",
        "worker-src 'self' blob:",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self' https://*.hsforms.com https://script.google.com",
        "upgrade-insecure-requests",
    ])
    meta = (f'<meta http-equiv="Content-Security-Policy" content="{policy}">\n'
            '<meta name="referrer" content="strict-origin-when-cross-origin">\n')
    return html.replace("<head>", "<head>\n" + meta, 1) if "<head>" in html else html


def main():
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    shutil.copytree(ROOT / "assets", DIST / "assets", ignore=shutil.ignore_patterns(*UNUSED_ASSETS))
    shutil.copy(SRC / "site.css", DIST / "assets" / "site.css")
    if POSTS or LI:
        PAGES["writing.html"] = ("Writing: newsletter and LinkedIn posts on sales and AI | Harry James Coburn",
                                 "Harry James Coburn's newsletter and LinkedIn posts on go-to-market and AI in sales: "
                                 "what goes wrong, what to change, and what happened when real companies did it.")
    for h in HOLD:
        PAGES.pop(h, None)
    for name in PAGES:
        src = writing_html() if name == "writing.html" else (SRC / name).read_text()
        (DIST / name).write_text(fill(name, src))
    (DIST / "impressum.html").write_text(new_tab(simple_page("Impressum", impressum_html(), "impressum.html")))
    (DIST / "privacy.html").write_text(new_tab(simple_page("Privacy policy", privacy_html(), "privacy.html")))
    write_static()
    if not any(p.strip() for p in CFG["prices"].values()):
        warnings.append("Prices are hidden: each offer shows 'Price on request'.")
    print(f"Built {DIST}: {', '.join(PAGES)}, impressum.html, privacy.html")
    if warnings:
        print("\nBefore go-live:")
        for w in warnings:
            print(f"  - {w}")


if __name__ == "__main__":
    main()

