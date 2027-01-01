"""Buat ulang kartu Wrapped. Dengan GITHUB_TOKEN: data live; tanpa token: pakai data.json."""
import json, os, re, datetime as dt, urllib.request
from pathlib import Path
from collections import Counter
from xml.sax.saxutils import escape
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen

USER = "FIQTOR"
HERE = Path(__file__).parent
OUT = HERE.parent / "wrapped"
TOKEN = os.getenv("GITHUB_TOKEN")
TODAY = dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).date()
YEAR = TODAY.year
BG, INK, WHITE = "#0E0E10", "#111111", "#FFFDF5"
LIME, PINK, BLUE, LILAC, ORANGE = "#DBFF4A", "#FF6BAE", "#2414F5", "#C3B5FF", "#FF5B1F"

def api(url, body=None):
    req = urllib.request.Request(url, data=body and json.dumps(body).encode(),
                                 headers={"Authorization": f"Bearer {TOKEN}", "User-Agent": USER})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

def load():
    if not TOKEN:
        return json.loads((HERE / "data.json").read_text())
    yq = """query($u:String!){user(login:$u){contributionsCollection{contributionYears}}}"""
    yres = api("https://api.github.com/graphql", {"query": yq, "variables": {"u": USER}})
    years = sorted(set(yres["data"]["user"]["contributionsCollection"]["contributionYears"]) | {YEAR})
    q = """query($u:String!,$f:DateTime!,$t:DateTime!){user(login:$u){contributionsCollection(from:$f,to:$t){
      contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}"""
    days = {}
    for y in years:
        res = api("https://api.github.com/graphql", {
            "query": q,
            "variables": {"u": USER, "f": f"{y}-01-01T00:00:00+07:00", "t": f"{y}-12-31T23:59:59+07:00"},
        })
        weeks = res["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
        for w in weeks:
            for d in w["contributionDays"]:
                days[d["date"]] = d["contributionCount"]
    days = dict(sorted(days.items()))
    repos, page = [], 1
    while True:
        chunk = api(f"https://api.github.com/users/{USER}/repos?per_page=100&page={page}")
        repos += [dict(name=r["name"], stars=r["stargazers_count"], forks=r["forks_count"],
                       lang=r["language"], fork=r["fork"]) for r in chunk]
        if len(chunk) < 100:
            break
        page += 1
    # Fetch language bytes across all non-fork public repos (paginated)
    lq = """query($u:String!,$after:String){user(login:$u){repositories(first:100,after:$after,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){
      pageInfo{hasNextPage endCursor}
      nodes{languages(first:10,orderBy:{field:SIZE,direction:DESC}){edges{size node{name}}}}}}}"""
    langs, after = Counter(), None
    while True:
        lres = api("https://api.github.com/graphql", {"query": lq, "variables": {"u": USER, "after": after}})
        rc = lres["data"]["user"]["repositories"]
        for node in rc["nodes"]:
            for edge in node["languages"]["edges"]:
                langs[edge["node"]["name"]] += edge["size"]
        if not rc["pageInfo"]["hasNextPage"]:
            break
        after = rc["pageInfo"]["endCursor"]
    data = dict(days=days, repos=repos, langs=dict(langs.most_common()))
    (HERE / "data.json").write_text(json.dumps(data))
    return data

FONTS = {w: TTFont(HERE / "fonts" / f"bricolage-grotesque-latin-{w}-normal.woff") for w in (500, 800)}

def text(s, x, y, size, fill=INK, w=800, anchor="start", maxw=None):
    """Teks dijadikan path supaya font tampil sama di semua perangkat."""
    f = FONTS[w]; cmap = f.getBestCmap(); gs = f.getGlyphSet()
    names = [cmap.get(ord(c), cmap[32]) for c in s]
    width = sum(gs[n].width for n in names)
    k = size / f["head"].unitsPerEm
    if maxw and width * k > maxw:
        k = maxw / width
    x -= width * k * {"start": 0, "middle": .5, "end": 1}[anchor]
    out, adv = [], 0
    for n in names:
        p = SVGPathPen(gs); gs[n].draw(p)
        if p.getCommands():
            cmd = re.sub(r"-?\d+\.\d+", lambda m: str(round(float(m.group()))), p.getCommands())
            out.append(f'<path transform="translate({adv} 0)" d="{cmd}"/>')
        adv += gs[n].width
    return f'<g fill="{fill}" transform="translate({x:.1f} {y}) scale({k:.5f} {-k:.5f})">{"".join(out)}</g>'

def rect(x, y, w, h, fill, r=22):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"/>'

def up(body, delay=0):
    return f'<g class="up" style="animation-delay:{delay}s">{body}</g>'

def star(x, y, s, fill, cls=""):
    return (f'<g transform="translate({x} {y})"><path class="{cls}" fill="{fill}" d="M0 {-s}Q{s*.16} {-s*.16} {s} 0'
            f'Q{s*.16} {s*.16} 0 {s}Q{-s*.16} {s*.16} {-s} 0Q{-s*.16} {-s*.16} 0 {-s}Z"/></g>')

def save(name, w, h, body, label, bg=BG):
    css = ("<style>.f{animation:f 6s ease-in-out infinite}.t{animation:t 3s ease-in-out infinite;transform-box:fill-box;transform-origin:center}"
           "@keyframes f{50%{transform:translateY(-12px)}}@keyframes t{50%{transform:scale(.55) rotate(45deg)}}"
           ".up{animation:up .9s ease-out backwards}@keyframes up{from{opacity:0;transform:translateY(24px)}}"
           ".g{animation:g 1.2s ease-out backwards;transform-box:fill-box;transform-origin:left bottom}@keyframes g{0%{transform:scaleY(0)}to{transform:scaleY(1)}}"
           ".w{animation:w 1.4s ease-out backwards;transform-box:fill-box;transform-origin:left}@keyframes w{0%{transform:scaleX(0)}to{transform:scaleX(1)}}"
           ".s{animation:s 10s linear infinite;transform-box:fill-box;transform-origin:left}@keyframes s{0%{transform:scaleX(0)}20%,100%{transform:scaleX(1)}}"
           ".p{animation:p 4s ease-in-out infinite;transform-box:fill-box;transform-origin:center}@keyframes p{8%{transform:scale(1.09)}16%{transform:scale(1)}}"
           "@media(prefers-reduced-motion:reduce){*,::before,::after{animation:none!important;transition:none!important}}"
           "</style>")
    (OUT / f"{name}.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{escape(label)}">'
        f'{css}{rect(0, 0, w, h, bg, 28)}{body}</svg>')

data = load()
all_days = {dt.date.fromisoformat(k): v for k, v in data["days"].items()}
all_days = {d: v for d, v in sorted(all_days.items()) if d <= TODAY}
roll_start = TODAY - dt.timedelta(days=364)
roll_days = {d: v for d, v in all_days.items() if roll_start <= d <= TODAY}
total = sum(roll_days.values())

def shift_month(year, month, delta):
    idx = year * 12 + (month - 1) + delta
    return idx // 12, idx % 12 + 1

last12 = [shift_month(TODAY.year, TODAY.month, i - 11) for i in range(12)]
last12_counts = [sum(v for d, v in all_days.items() if (d.year, d.month) == ym) for ym in last12]

month_totals = Counter()
for d, v in all_days.items():
    month_totals[(d.year, d.month)] += v
(bm_y, bm_m), bm_val = max(month_totals.items(), key=lambda x: x[1]) if month_totals else ((YEAR, 1), 0)

week = [sum(v for d, v in all_days.items() if d.weekday() == i) for i in range(7)]
bd = week.index(max(week))

longest = run = 0
for v in all_days.values():
    run = run + 1 if v else 0
    longest = max(longest, run)
current, d = 0, TODAY if all_days.get(TODAY) else TODAY - dt.timedelta(1)
while all_days.get(d):
    current += 1; d -= dt.timedelta(1)
repos = data["repos"]
stars = sum(r["stars"] for r in repos); forks = sum(r["forks"] for r in repos)
MN = "January February March April May June July August September October November December".split()
MN_SHORT = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
WD = "Mon Tue Wed Thu Fri Sat Sun".split()
WD_FULL = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()
bm_short = f"{MN_SHORT[bm_m - 1]} {bm_y}"
bm_full = f"{MN[bm_m - 1]} {bm_y}"

# Hero: story 5 slide, tiap slide 4 detik
slides = [
    (("FIQTOR", WHITE), ("GitHub", LIME), ("Wrapped", WHITE), "AI × Software Engineer from Indonesia."),
    (("I made", WHITE), (f"{total:,}", LIME), ("contributions", WHITE), "In the last 365 days."),
    (("Longest streak", WHITE), (f"{longest} days", LIME), ("in a row", WHITE), f"All-time · Current streak: {current}."),
    (("Best month", WHITE), (bm_short, LIME), (f"Best day: {WD[bd]}", WHITE), f"All-time · {bm_val:,} contributions in {bm_full}."),
    (("My repos got", WHITE), (f"{stars:,} stars", LIME), (f"and {forks:,} forks", WHITE), f"Across {len(repos)} public repos."),
]
b = text(f"GitHub Wrapped  /  @{USER}", 50, 70, 22, LIME, 500)
css = ""
for i, (l1, l2, l3, note) in enumerate(slides):
    a, z = i * 20, (i + 1) * 20
    # segmen garis: kosong, terisi saat slidenya tampil, lalu tetap penuh sampai putaran selesai
    css += f".s{i}{{animation:s{i} 20s linear infinite;transform-box:fill-box;transform-origin:left}}"
    css += f"@keyframes s{i}{{0%,{a}%{{transform:scaleX(0)}}{z}%,100%{{transform:scaleX(1)}}}}"
    css += f".v{i}{{animation:v{i} 20s linear infinite}}@keyframes v{i}{{"
    css += (f"0%{{opacity:0}}{a}%{{opacity:0}}" if i else "0%{opacity:0}")
    css += f"{a+2}%,{z-1}%{{opacity:1}}{z}%,100%{{opacity:0}}}}"
    b += rect(50 + i * 182, 24, 172, 6, "#3A3A40", 3) + f'<g class="s{i}">{rect(50 + i * 182, 24, 172, 6, WHITE, 3)}</g>'
    body = "".join(text(t, 46, 172 + j * 96, 100, c, maxw=570) for j, (t, c) in enumerate((l1, l2, l3)))
    body += text(note, 50, 420, 25, WHITE, 500, maxw=570)
    b += f'<g class="v{i}" opacity="{0 if i else 1}">{body}</g>'
b += f"<style>{css}</style>"
b += f'<g class="f"><circle cx="820" cy="163" r="128" fill="{LIME}"/></g>'
b += f'<path d="M732 432V422C732 327 809 250 904 250H952V408Q952 432 928 432Z" fill="{PINK}"/>'
b += f'<g class="f" style="animation-delay:-3s"><rect x="645" y="220" width="125" height="125" rx="24" fill="{BLUE}" transform="rotate(-10 707 282)"/></g>'
b += star(852, 262, 40, WHITE, "t")
save("hero", 1000, 460, b, f"{USER} GitHub Wrapped")

# Stats
b = rect(24, 24, 636, 326, LIME) + text("Contributions · last 365 days", 52, 68, 23, INK, 500) + up(text(f"{total:,}", 46, 186, 128), .2)
top = max(last12_counts) or 1
for i, (ym, v) in enumerate(zip(last12, last12_counts)):
    x, hh = 54 + i * 49.5, max(6, v / top * 92)
    b += f'<rect class="g" style="animation-delay:{i*.08:.2f}s;animation-fill-mode:backwards" x="{x}" y="{308-hh:.1f}" width="34" height="{hh:.1f}" rx="6" fill="{INK}" opacity="{1 if v == top else .28}"/>'
    b += text(MN[ym[1] - 1][0], x + 17, 332, 17, INK, 500, "middle")
b += rect(676, 24, 300, 326, PINK) + text("Longest streak · all-time", 704, 68, 22, INK, 500, maxw=246) + up(text(str(longest), 698, 215, 150, maxw=250), .4)
b += text("days in a row", 704, 260, 32) + text(f"Current streak: {current} day{'' if current == 1 else 's'}", 704, 320, 21, INK, 500)
for x, fill, fg, title, big, note in (
    (24, LILAC, INK, "Best month · all-time", bm_short, f"{bm_val:,} contributions"),
    (345, ORANGE, INK, "Best day · all-time", WD[bd], f"{week[bd]:,} on {WD_FULL[bd]}s"),
    (666, BLUE, WHITE, "Stars · all-time", f"{stars:,}", f"{forks:,} forks across {len(repos)} repos")):
    b += rect(x, 366, 310, 210, fill) + text(title, x + 26, 408, 22, fg, 500, maxw=260)
    b += up(text(big, x + 24, 508, 78, fg, maxw=262), .5 + x / 2000) + text(note, x + 26, 550, 20, fg, 500, maxw=260)
b += star(940, 404, 20, LIME)
save("stats", 1000, 600, b, f"{total:,} contributions (last 365 days), all-time longest streak {longest} days, best month {bm_short} ({bm_val:,}), best day {WD[bd]} ({week[bd]:,}), {stars:,} stars, {forks:,} forks")

# Languages (by code bytes, fallback to repo count)
raw_langs = data.get("langs")
c = Counter(raw_langs) if raw_langs else Counter(r["lang"] for r in repos if r["lang"] and not r["fork"])
rank = c.most_common(4); rest = sum(c.values()) - sum(n for _, n in rank)
if rest: rank.append(("Other", rest))
cols = [LIME, PINK, LILAC, ORANGE, WHITE]; n_all = sum(n for _, n in rank) or 1
b = text("Top languages · by code size" if raw_langs else "Top languages", 40, 62, 24, WHITE, 500) + text(rank[0][0] if rank else "", 960, 76, 52, WHITE, anchor="end")
b += '<clipPath id="c"><rect x="40" y="102" width="920" height="42" rx="21"/></clipPath><g clip-path="url(#c)">'
x = 40
for (_, n), col in zip(rank, cols):
    ww = 920 * n / n_all; b += f'<g class="w">{rect(round(x, 1), 102, round(ww, 1), 42, col, 0)}</g>'; x += ww
b += "</g>"
for i, ((nm, n), col) in enumerate(zip(rank, cols)):
    x = 40 + i * 188
    b += f'<circle cx="{x+8}" cy="181" r="8" fill="{col}"/>' + text(f"{nm} {round(n/n_all*100)}%", x + 25, 188, 20, WHITE, 500, maxw=152)
save("languages", 1000, 220, b, "Top languages")

# What I do
b = ""
for x, fill, fg, t1, t2, lines in (
    (24, BLUE, WHITE, "AI", "Engineering", ["LLM apps and chatbots,", "automation, and agents", "tied to business goals."]),
    (345, ORANGE, INK, "Full", "Stack", ["React 19, Next.js, Node,", "Express, Laravel,", "TypeScript, SQL."]),
    (666, LILAC, INK, "Motion", "& Interaction", ["Micro-interactions,", "Three.js, Framer Motion,", "product polish."])):
    b += '<g>'
    b += rect(x, 24, 310, 300, fill) + text(t1, x + 24, 100, 64, fg) + text(t2, x + 26, 144, 34, fg)
    b += "".join(text(l, x + 26, 224 + i * 32, 21, fg, 500, maxw=264) for i, l in enumerate(lines))
    b += "</g>"
for i, (k, v) in enumerate((("Building", "IARTY AI, an AI-powered product platform"),
                            ("Learning", "LLM orchestration, RAG, agentic workflows"),
                            ("Open to", "AI engineering, full-stack, and product roles"))):
    y = 384 + i * 46
    b += up(text(k, 40, y, 25, LIME) + text(v, 210, y, 25, WHITE, 500), .3 + i * .25)
save("about", 1000, 506, b, "AI engineering, full-stack, motion and interaction")

# Projects
STAR_ICO = "M8 .25a.75.75 0 0 1 .673.418l1.882 3.815 4.21.612a.75.75 0 0 1 .416 1.279l-3.046 2.97.719 4.192a.751.751 0 0 1-1.088.791L8 12.347l-3.766 1.98a.75.75 0 0 1-1.088-.79l.72-4.194L.818 6.374a.75.75 0 0 1 .416-1.28l4.21-.611L7.327.668A.75.75 0 0 1 8 .25Z"
FORK_ICO = "M5 5.372v.878c0 .414.336.75.75.75h4.5a.75.75 0 0 0 .75-.75v-.878a2.25 2.25 0 1 1 1.5 0v.878a2.25 2.25 0 0 1-2.25 2.25h-1.5v2.128a2.251 2.251 0 1 1-1.5 0V8.5h-1.5A2.25 2.25 0 0 1 3.5 6.25v-.878a2.25 2.25 0 1 1 1.5 0ZM5 3.25a.75.75 0 1 0-1.5 0 .75.75 0 0 0 1.5 0Zm6.75.75a.75.75 0 1 0 0-1.5.75.75 0 0 0 0 1.5Zm-3 8.75a.75.75 0 1 0-1.5 0 .75.75 0 0 0 1.5 0Z"
def tw8(s, sz=21):
    f = FONTS[800]; cm = f.getBestCmap(); gs = f.getGlyphSet()
    return sum(gs[cm.get(ord(c), cm[32])].width for c in s) * sz / f["head"].unitsPerEm
info = {r["name"]: r for r in repos}
for repo, title, lines, fill, fg in (
    ("flowers-for-someone", "Flowers for Someone", ["Open-source template to send", "animated flowers."], PINK, INK),
    ("Word-Love-Code", "Word Love Code", ["A love message, written", "in code."], LIME, INK),
    ("cryptopulse", "CryptoPulse", ["Crypto market web app", "built with TypeScript."], BLUE, WHITE),
    ("particle-handtracker", "Particle Handtracker", ["Particles you control", "with your hands."], LILAC, INK),
    ("personal-finance-management", "Finance Manager", ["Keep track of your", "personal money."], ORANGE, INK),
    ("personal-website-customize-your-own", "Create Your Own", ["Build your own version", "of fiqtor.pages.dev."], WHITE, INK)):
    r = info.get(repo, {"stars": 0, "forks": 0, "lang": None})
    b = text(title, 30, 68, 40, fg, maxw=430) + "".join(text(l, 32, 116 + i * 31, 22, fg, 500) for i, l in enumerate(lines))
    mx = 32
    items_meta = []
    if r["lang"]:
        items_meta.append((None, r["lang"]))
    if r["stars"]:
        items_meta.append((STAR_ICO, f'{r["stars"]} star' + ('s' if r['stars'] > 1 else '')))
    if r["forks"]:
        items_meta.append((FORK_ICO, f'{r["forks"]} fork' + ('s' if r['forks'] > 1 else '')))
    for ico, lbl in items_meta:
        if ico:
            b += f'<path d="{ico}" fill="{fg}" transform="translate({mx:.1f} 195) scale(1.125)"/>'
            mx += 24
        b += text(lbl, mx, 212, 21, fg)
        mx += tw8(lbl, 21) + 24
    save(f"p-{repo}", 490, 240, b, title, fill)

# Stack
ICONS = json.loads((HERE / "icons.json").read_text()) if (HERE / "icons.json").exists() else {}
b, y = "", 62
for group, fill, fg, items in (
    ("Languages", LIME, INK, "TypeScript JavaScript PHP Python Go C++ C# Solidity Lua HTML CSS"),
    ("Frontend", PINK, INK, "React Next.js Tailwind Bootstrap Redux jQuery Framer_Motion Swiper Three.js"),
    ("Backend and data", LILAC, INK, "Laravel Node.js Express MySQL PostgreSQL MariaDB Prisma Redis Amazon_RDS JWT"),
    ("Cloud, tools and AI", ORANGE, INK, "Git Docker AWS Vercel GitHub_Actions OpenAI n8n MediaPipe Unity cPanel"),
    ("Integrations", BLUE, WHITE, "Midtrans RajaOngkir Web3_/_EVM")):
    b += text(group, 40, y, 24, WHITE, 500); y += 20; x = 40
    for it in items.split():
        it = it.replace("_", " "); f = FONTS[800]; cm = f.getBestCmap(); gs = f.getGlyphSet()
        tw = sum(gs[cm[ord(ch)]].width for ch in it) * 21 / f["head"].unitsPerEm
        d = ICONS.get(it)
        if d:
            ww = tw + 60
            if x + ww > 960: x, y = 40, y + 54
            icon = f'<path d="{d}" fill="{fg}" transform="translate({x + 14:.1f} {y + 12}) scale(0.83333)"/>'
            pill = rect(round(x), y, round(ww), 44, fill, 22) + icon + text(it, x + 42, y + 29, 21, fg)
        else:
            ww = tw + 36
            if x + ww > 960: x, y = 40, y + 54
            pill = rect(round(x), y, round(ww), 44, fill, 22) + text(it, x + 18, y + 29, 21, fg)
        b += f'<g style="animation-delay:{(x + y) / 500:.2f}s">{pill}</g>'; x += ww + 10
    y += 94
save("stack", 1000, y - 30, b, "Tech stack")

# Footer
b = text("Thanks for stopping by.", 40, 108, 66, INK) + text("Let’s build something.", 42, 156, 30, INK, 500)
b += star(900, 100, 58, BLUE) + star(822, 148, 24, WHITE)
save("footer", 1000, 200, b, "Thanks for stopping by", LIME)
print(total, longest, current, bm_short, WD[bd], stars, forks, len(repos), rank)
