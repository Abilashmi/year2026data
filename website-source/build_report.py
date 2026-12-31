"""Build the Jan–Dec 2026 reports PDF document from the dashboard's CSV files.

Usage: python -I build_report.py <data_dir> <out_html>
"""
import csv, os, sys, html
from datetime import date

DATA, OUT = sys.argv[1], sys.argv[2]

def rows(name):
    with open(os.path.join(DATA, name), encoding='utf-8') as f:
        return list(csv.DictReader(f))

def n(v):
    try: return float(v)
    except (TypeError, ValueError): return 0.0

esc = html.escape

# ---------- formatting ----------
def fint(v): return f"{int(round(v)):,}"
def inr(v):
    s = str(int(round(abs(v))))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:]); head = head[:-2]
        if head: parts.insert(0, head)
        s = ','.join(parts) + ',' + tail
    return ('−' if v < 0 else '') + '₹' + s
def inr_axis(v):
    def t(x):
        x = round(x * 10) / 10
        return str(int(x)) if x == int(x) else str(x)
    a = abs(v)
    if a >= 1e7: return '₹' + t(v / 1e7) + 'Cr'
    if a >= 1e5: return '₹' + t(v / 1e5) + 'L'
    if a >= 1e3: return '₹' + t(v / 1e3) + 'K'
    return '₹' + t(v)
MON = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec']
MON_LONG = ['January','February','March','April','May','June','July','August','September','October','November','December']
def mon(m): return MON[int(m[5:7]) - 1]
def mon_long(m): return MON_LONG[int(m[5:7]) - 1]
def fdate(s):
    d = date.fromisoformat(s); return f"{MON[d.month-1]} {d.day}, {d.year}"

# ---------- data ----------
brands = rows('brand_revenue.csv')
last_year = rows('brand_last_year.csv')[0]
this_lakhs = sum(n(b['amount_lakhs']) for b in brands)
last_lakhs = n(last_year['amount_lakhs'])
inc_lakhs = this_lakhs - last_lakhs
growth = round(inc_lakhs / last_lakhs * 100, 2)

pk = rows('partner_kpis.csv')[0]
apps = rows('partner_apps.csv')
launches = rows('partner_launches.csv')
installs = rows('partner_installs_monthly.csv')
rev_est = rows('partner_revenue_monthly_estimated.csv')
fx = rows('usd_inr_rate.csv')[0]
RATE = n(fx['rate'])
def to_inr(usd): return round(n(usd) * RATE)

eng = rows('engagement_monthly.csv')
ek = rows('engagement_kpis.csv')[0]
eng_total = sum(n(r['activities']) for r in eng)
eng_q4 = sum(n(r['activities']) for r in eng if r['month'] in ('2026-10', '2026-11', '2026-12'))

lk = rows('learning_kpis.csv')[0]
teams = rows('learning_teams.csv')
lact = rows('learning_activity_estimated.csv')
lach = rows('learning_achievements.csv')[0]
learners = sum(n(t['learners']) for t in teams)
behind = sum(n(t['behind']) for t in teams)
on_time_pct = round((learners - behind) / learners * 100)
courses_done_pct = round(n(lk['completed']) / n(lk['unique_courses']) * 100) if n(lk['unique_courses']) else 0

rk = rows('recruitment_kpis.csv')[0]
calls, hires = n(rk['calls_made']), n(rk['people_recruited'])
calls_per_hire = int(calls // hires) if hires else 0

# ---------- colors ----------
BLUE, ORANGE, AQUA, YELLOW = '#257de0', '#f47230', '#00b894', '#f2a600'
GREY, GOOD, BAD, NAVY = '#9aa1ab', '#0aac23', '#dc3c3d', '#1757ac'
APPS = ['Brix-Convert', 'Brix-TryOn', 'BRIX: Bundles, Packs & Upsells', 'Pushnova']
APP_COLORS = [BLUE, ORANGE, AQUA, YELLOW]

# ---------- svg helpers ----------
def tw(s, px=12): return len(s) * px * 0.56  # rough text width for Segoe UI

def vbar(x, y, w, h, r):
    if h <= 0 or w <= 0: return ''
    r = max(0, min(r, h, w / 2))
    return (f"M{x:.2f},{y+h:.2f}V{y+r:.2f}A{r},{r} 0 0 1 {x+r:.2f},{y:.2f}"
            f"H{x+w-r:.2f}A{r},{r} 0 0 1 {x+w:.2f},{y+r:.2f}V{y+h:.2f}Z")

def hbar(x, y, w, h, r):
    if h <= 0 or w <= 0: return ''
    r = max(0, min(r, w, h / 2))
    return (f"M{x:.2f},{y:.2f}H{x+w-r:.2f}A{r},{r} 0 0 1 {x+w:.2f},{y+r:.2f}"
            f"V{y+h-r:.2f}A{r},{r} 0 0 1 {x+w-r:.2f},{y+h:.2f}H{x:.2f}Z")

def nice_ticks(vmax, count=4):
    import math
    if vmax <= 0: return [0, 1]
    raw = vmax / count
    p = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 5, 10):
        step = m * p
        if step >= raw: break
    top = math.ceil(vmax / step) * step
    k = int(round(top / step))
    return [round(i * step, 6) for i in range(k + 1)]

def svg_hbars(items, width, row_h=24, bar_h=14, vmax=None, aria=''):
    """items: (label, value, text, color)"""
    ml = max(tw(i[0]) for i in items) + 14
    mr = max(tw(i[2], 12) for i in items) + 16
    H = len(items) * row_h + 4
    vmax = vmax or max(i[1] for i in items) or 1
    plot = max(20, width - ml - mr)
    out = [f'<svg width="{width}" height="{H}" viewBox="0 0 {width} {H}" role="img" aria-label="{esc(aria)}">',
           f'<line x1="{ml+.5}" x2="{ml+.5}" y1="0" y2="{H}" class="ax"/>']
    for k, (label, v, text, color) in enumerate(items):
        y = 2 + k * row_h
        w = max(3, v / vmax * plot) if v > 0 else 0
        out.append(f'<text x="{ml-12}" y="{y+row_h/2}" dy="0.35em" text-anchor="end" class="yl">{esc(label)}</text>')
        out.append(f'<path d="{hbar(ml+1, y+(row_h-bar_h)/2, w, bar_h, 4)}" fill="{color}" data-tip="{esc(label)}: {esc(text)}"/>')
        out.append(f'<text x="{ml+1+w+9}" y="{y+row_h/2}" dy="0.35em" class="vl">{esc(text)}</text>')
    out.append('</svg>')
    return ''.join(out)

def svg_columns(cols, keys, colors, width, height=240, stacked=False, yfmt=fint, label_max=False, aria='', names=None, tipfmt=None):
    names = names or keys
    tipfmt = tipfmt or yfmt
    def tip(label, j, v):
        return esc(f'{label}: {tipfmt(v)}' if len(keys) == 1 else f'{label} · {names[j]}: {tipfmt(v)}')
    """cols: (label, {key: value})"""
    mt, mb = (22 if label_max else 10), 24
    totals = [(sum(v.values()) if stacked else max(v.values())) for _, v in cols]
    ticks = nice_ticks(max(totals) or 1)
    top = ticks[-1]
    ml = max(tw(yfmt(t), 11) for t in ticks) + 12
    mr = 4
    def y(v): return mt + (height - mt - mb) * (1 - v / top)
    n_ = len(cols)
    step = (width - ml - mr) / (n_ + 0.2)
    band = step * 0.78
    out = [f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{esc(aria)}">']
    for t in ticks:
        yy = round(y(t)) + 0.5
        out.append(f'<line x1="{ml}" x2="{width-mr}" y1="{yy}" y2="{yy}" class="{"ax" if t == 0 else "gr"}"/>')
        out.append(f'<text x="{ml-10}" y="{y(t)}" dy="0.32em" text-anchor="end" class="tk">{esc(yfmt(t))}</text>')
    vmax = max(totals)
    for i, (label, vals) in enumerate(cols):
        bx = ml + step * 0.1 + i * step + (step - band) / 2
        out.append(f'<text x="{bx+band/2}" y="{height-6}" text-anchor="middle" class="tk">{esc(label)}</text>')
        if stacked:
            w = min(24, band); x0 = bx + (band - w) / 2; acc = 0
            segs = [(j, vals[k]) for j, k in enumerate(keys) if vals[k] > 0]
            for si, (j, v) in enumerate(segs):
                y0, y1 = y(acc), y(acc + v); acc += v
                h = y0 - y1 - (2 if si > 0 else 0)
                out.append(f'<path d="{vbar(x0, y1, w, h, 4 if si == len(segs)-1 else 0)}" fill="{colors[j]}" data-tip="{tip(label, j, v)}"/>')
        else:
            k_ = len(keys); gap = 2
            bw = min(12 if k_ > 1 else 24, (band - gap * (k_ - 1)) / k_)
            start = bx + (band - (k_ * bw + gap * (k_ - 1))) / 2
            for j, k in enumerate(keys):
                v = vals[k]
                if v > 0:
                    out.append(f'<path d="{vbar(start + j*(bw+gap), y(v), bw, y(0)-y(v), 4)}" fill="{colors[j]}" data-tip="{tip(label, j, v)}"/>')
        if label_max and totals[i] == vmax and vmax > 0:
            out.append(f'<text x="{bx+band/2}" y="{y(totals[i])-7}" text-anchor="middle" class="vl">{esc(yfmt(totals[i]))}</text>')
    out.append('</svg>')
    return ''.join(out)

# ---------- building blocks ----------
def kpi(label, value, sub='', tone='', subcls=''):
    s = f'<p class="kpi-sub {subcls}">{sub}</p>' if sub else ''
    return f'<div class="kpi"><p class="kpi-label">{esc(label)}</p><p class="kpi-value {tone}">{value}</p>{s}</div>'

def legend(items):
    return '<ul class="legend">' + ''.join(f'<li><i style="background:{c}"></i>{esc(t)}</li>' for t, c in items) + '</ul>'

def card(title, body, cap='', badge=False, cls=''):
    b = '<span class="badge">Estimated</span>' if badge else ''
    c = f'<p class="cap">{cap}</p>' if cap else ''
    return f'<div class="card {cls}"><h3>{esc(title)}{b}</h3>{c}{body}</div>'

def table(head, body_rows, foot=None, num_cols=()):
    th = ''.join(f'<th class="{"num" if i in num_cols else ""}">{esc(h)}</th>' for i, h in enumerate(head))
    tb = ''.join('<tr>' + ''.join(f'<td class="{"num" if i in num_cols else ""}">{esc(str(c))}</td>' for i, c in enumerate(r)) + '</tr>' for r in body_rows)
    tf = ''
    if foot:
        tf = '<tfoot><tr>' + ''.join(f'<td class="{"num" if i in num_cols else ""}">{esc(str(c))}</td>' for i, c in enumerate(foot)) + '</tr></tfoot>'
    return f'<table><thead><tr>{th}</tr></thead><tbody>{tb}</tbody>{tf}</table>'

pages = []
def page(section, sub, body, cont=False):
    pages.append((section, sub, body, cont))

# ---------- Sales · Brand revenue ----------
sorted_brands = sorted(brands, key=lambda b: -n(b['amount_lakhs']))
brand_svg = svg_hbars([(b['brand'], n(b['amount_lakhs']), fint(n(b['amount_lakhs'])), BLUE) for b in sorted_brands],
                      width=600, row_h=24, bar_h=14, aria='Amount by brand in lakhs')
yoy_svg = svg_hbars([('Last year', last_lakhs / 100, f'₹{last_lakhs/100:.2f} cr', GREY),
                     ('Current total', this_lakhs / 100, f'₹{this_lakhs/100:.2f} cr', BLUE)],
                    width=400, row_h=44, bar_h=22, aria='Last year vs current total')
body = (
    '<div class="kpis k5">'
    + kpi('Brands', fint(len(brands)), 'In the brand-wise list')
    + kpi('Current total', f'₹{this_lakhs/100:.2f} cr', f'{fint(this_lakhs)} lakhs')
    + kpi('Last year', f'₹{last_lakhs/100:.2f} cr', f'{fint(last_lakhs)} lakhs')
    + kpi('Net increase', f'+₹{inc_lakhs/100:.2f} cr', f'+{fint(inc_lakhs)} lakhs', 'good')
    + kpi('YoY growth', f'+{growth:.2f}%', 'vs last year', 'good')
    + '</div><div class="row">'
    + '<div class="col" style="flex:7">' + card('Brand-wise amounts', brand_svg, '₹ lakhs, highest first') + '</div>'
    + '<div class="col stack" style="flex:5">'
    + f'<div class="callout"><p class="callout-label">Year over year</p><p class="callout-text">Overall revenue increased by <b>₹{inc_lakhs/100:.2f} crore</b>, representing <b>{growth:.2f}%</b> year-over-year growth.</p></div>'
    + card('Last year vs current total', yoy_svg, '₹ crore')
    + '</div></div>'
)
page('Sales · Brand revenue', 'Brand-wise amounts and year-over-year growth', body)

# ---------- BRIX partners (page 1: headline + monthly) ----------
months = sorted({r['month'] for r in rev_est})
rev_cols = []
for m in months:
    vals = {a: 0 for a in APPS}
    for r in rev_est:
        if r['month'] == m: vals[r['app']] = to_inr(r['net_revenue_usd'])
    rev_cols.append((mon(m), vals))
rev_svg = svg_columns(rev_cols, APPS, APP_COLORS, width=500, height=250, stacked=True, yfmt=inr_axis, tipfmt=inr, aria='Estimated net revenue by month and app')
inst_cols = [(mon(r['month']), {'i': n(r['installs']), 'u': n(r['uninstalls'])}) for r in installs]
inst_svg = svg_columns(inst_cols, ['i', 'u'], [BLUE, ORANGE], width=500, height=250, aria='Installs and uninstalls by month', names=['Installs', 'Uninstalls'])
fx_line = f'Revenue shown in rupees, converted at ₹{RATE:.2f} per US dollar ({esc(fx["source"])}, {fdate(fx["as_of"])}).'
body = (
    '<div class="kpis k4">'
    + kpi('Net revenue', inr(to_inr(pk['net_revenue_usd'])), f"After Shopify's fee, from {inr(to_inr(pk['gross_revenue_usd']))} gross")
    + kpi('Active stores now', fint(n(pk['active_stores_now'])), 'With any app installed')
    + kpi('Paying stores now', fint(n(pk['paying_stores_now'])), 'On an active paid plan')
    + kpi('Published apps', fint(n(pk['apps_launched'])), 'Launched in this period')
    + '</div><div class="row">'
    + '<div class="col">' + card('Net revenue by month', legend(list(zip(APPS, APP_COLORS))) + rev_svg,
        'Monthly split measured from the chart in the partner report (about ±₹1,400 a month). Yearly totals by app are exact.', badge=True) + '</div>'
    + '<div class="col">' + card('Installs and uninstalls by month', legend([('Installs', BLUE), ('Uninstalls', ORANGE)]) + inst_svg,
        'Installs include reinstalls') + '</div>'
    + '</div>'
)
page('BRIX partners', 'Revenue, stores and published apps, Jan 2026 – Dec 2026.<br>' + fx_line, body)

# ---------- BRIX partners (page 2: by app) ----------
app_rows = [[a['app'], inr(to_inr(a['net_revenue_usd'])), fint(n(a['active_now'])), fint(n(a['paying_now'])), fint(n(a['installs'])), fint(n(a['uninstalls']))] for a in apps]
by_app = sorted(apps, key=lambda a: -n(a['net_revenue_usd']))
app_svg = svg_hbars([(a['app'], to_inr(a['net_revenue_usd']), inr(to_inr(a['net_revenue_usd'])), APP_COLORS[APPS.index(a['app'])] if a['app'] in APPS else GREY) for a in by_app],
                    width=560, row_h=34, bar_h=16, aria='Net revenue by app')
body = (
    card('Revenue and stores by app',
         table(['App', 'Net revenue in period', 'Active now', 'Paying now', 'Installs in period', 'Uninstalls in period'], app_rows, num_cols=(1, 2, 3, 4, 5)),
         'A store using several apps is counted once for each, so store rows can add up to more than the totals above')
    + '<div class="row">'
    + '<div class="col" style="flex:6">' + card('Net revenue by app', app_svg, 'Jan–Dec 2026, rupees') + '</div>'
    + '<div class="col" style="flex:5">' + card('Published apps', table(['App Store listing', 'Launched'], [[l['app_listing'], fdate(l['launched'])] for l in launches])) + '</div>'
    + '</div>'
    + '<p class="foot">Installs include reinstalls. Development stores are left out: those with only test charges, or marked as test by hand. Data from the Shopify Partner API. Shopify notes transaction data is for analytics, not accounting — reconcile payouts against the Partner Dashboard.</p>'
)
page('BRIX partners', 'Revenue and stores by app', body, cont=True)

# ---------- Engagement (page 1) ----------
eng_svg = svg_columns([(mon(r['month']), {'a': n(r['activities'])}) for r in eng], ['a'], [BLUE], width=640, height=300, label_max=True, aria='Activities per month')
hl = ('<ul class="hl">'
      f'<li><b>Peak activity period</b>October–December recorded {fint(eng_q4)} activities combined.</li>'
      "<li><b>Special day celebrations</b>Pongal, Women's Day, Digifyce, Mother's Day, Onam, Diwali and Christmas.</li>"
      "<li><b>People initiatives</b>Labour's Day CSR initiative and gym subscription started in May.</li>"
      '<li><b>Meetings</b>March, August, October and December; includes tech-team meetings.</li></ul>')
body = (
    '<div class="kpis k6">'
    + kpi('Activities reported', fint(eng_total))
    + kpi('Special day celebrations', fint(n(ek['special_day_celebrations'])))
    + kpi('Outing / outdoor months', fint(n(ek['outing_months'])))
    + kpi('Meeting instances', fint(n(ek['meeting_instances'])))
    + kpi('CSR initiative', fint(n(ek['csr_initiatives'])))
    + kpi('Wellness initiative', fint(n(ek['wellness_initiatives'])))
    + '</div><div class="row">'
    + '<div class="col" style="flex:8">' + card('Monthly activity trend', eng_svg, 'Activities per month') + '</div>'
    + '<div class="col" style="flex:4">' + card('Engagement highlights', hl) + '</div>'
    + '</div>'
)
page('Employee engagement', 'Annual overview of activities, celebrations, outings, meetings and people initiatives', body)

# ---------- Engagement (page 2: table) ----------
eng_rows = [[mon_long(r['month']), fint(n(r['activities'])), r['special_day'] or '—', r['additional_engagement'] or '—'] for r in eng]
body = (
    card('Activities, special days and additional engagement',
         table(['Month', 'Activities', 'Special day / note', 'Additional engagement'], eng_rows,
               foot=['Total', fint(eng_total), f"{fint(n(ek['special_day_celebrations']))} named special days", f"{fint(n(ek['meeting_instances']))} meeting instances recorded"],
               num_cols=(1,)), cls='compact')
    + '<p class="foot">Counting note: Monthly activity figures are totalled as 62. Outing/outdoor engagement is shown across five months (January, May, August, October and November); individual event count may differ. Meeting total reflects four reported meeting instances/months.</p>'
)
page('Employee engagement', 'Monthly detail', body, cont=True)

# ---------- Learning ----------
STATUS = [('done', 'Done', GOOD), ('in_progress', 'In progress', GREY), ('missed', 'Missed', BAD)]
act_svg = svg_columns([(r['team'], {k: n(r[k]) for k, _, _ in STATUS}) for r in lact], [k for k, _, _ in STATUS], [c for _, _, c in STATUS],
                      width=500, height=300, stacked=True, aria='Estimated activity by team', names=[nm for _, nm, _ in STATUS])
rates = [(t['team'], round((n(t['learners']) - n(t['behind'])) / n(t['learners']) * 100) if n(t['learners']) else 0) for t in teams]
ont_svg = svg_hbars([(tm, v, f'{v}%', BLUE) for tm, v in rates], width=500, row_h=25, bar_h=12, vmax=100, aria='On-time rate by team')
team_rows = [[t['team'], fint(n(t['learners'])), fint(n(t['learners']) - n(t['behind'])), fint(n(t['behind'])), f'{v}%'] for t, (_, v) in zip(teams, rates)]
body = (
    '<div class="kpis k5">'
    + kpi('Learners', fint(learners), f"{fint(n(lk['unique_courses']))} unique courses")
    + kpi('Completed', fint(n(lk['completed'])), f"{courses_done_pct}% of courses at 100%")
    + kpi('Needs update', fint(behind), f'{fint(behind)} people overdue', subcls='bad')
    + kpi('Open courses', fint(n(lk['open_courses'])), 'Still open after 2 months', subcls='bad')
    + kpi('On-time updates', f'{on_time_pct}%', f"{fint(n(lk['average_progress_pct']))}% average progress")
    + '</div><div class="kpis k3">'
    + kpi('AI tournament', fint(n(lach['ai_tournaments'])))
    + kpi('Award', fint(n(lach['awards'])))
    + kpi('Certificates issued', fint(n(lach['certificates_issued'])))
    + '</div><div class="row">'
    + '<div class="col">' + card('Activity by team', legend([(nm, c) for _, nm, c in STATUS]) + act_svg,
        'Completed, still in progress, and months with no update. Measured from the chart in the learning screenshot; completed adds up to the 39 above.', badge=True) + '</div>'
    + '<div class="col">' + card('On-time rate by team', ont_svg, 'Share of people with no missed monthly update')
    + card('Teams', table(['Team', 'Learners', 'On time', 'Behind', 'On-time rate'], team_rows,
                          foot=['All teams', fint(learners), fint(learners - behind), fint(behind), f'{on_time_pct}%'], num_cols=(1, 2, 3, 4)), cls='compact mt')
    + '</div></div>'
)
page('Learning', '', body)

# ---------- Recruitment ----------
fun_svg = svg_hbars([('Calls made', calls, f'{fint(calls)}+', BLUE), ('People recruited', hires, fint(hires), NAVY)],
                    width=640, row_h=80, bar_h=34, aria='Calls made and people recruited')
body = (
    '<div class="kpis k3">'
    + kpi('People recruited', fint(hires))
    + kpi('Calls made', f'{fint(calls)}+')
    + kpi('Birthday celebrations', fint(n(rk['birthday_celebrations'])))
    + '</div><div class="row">'
    + '<div class="col" style="flex:8">' + card('From calls to hires', fun_svg, 'Calls made and people recruited in 2026, on one scale') + '</div>'
    + f'<div class="col callout" style="flex:4"><p class="callout-label">Calls per hire</p><p class="callout-text">About 1 hire for every <b>{calls_per_hire}+</b> calls made.</p></div>'
    + '</div>'
)
page('Recruitment', '', body)

# ---------- cover ----------
sections = []
for i, (sec, _, _, cont) in enumerate(pages):
    if not cont: sections.append((sec, i + 2))

CSS = """
@page { size: A4 landscape; margin: 0; }
* { box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
html, body { margin: 0; padding: 0; }
body { font-family: 'Segoe UI', system-ui, -apple-system, sans-serif; color: #111827; font-size: 12.5px; line-height: 1.45; }
.page { width: 297mm; height: 210mm; padding: 11mm 12mm 9mm; background: #f4f5f7; position: relative; overflow: hidden; page-break-after: always; break-after: page; display: flex; flex-direction: column; }
.page:last-child { page-break-after: auto; break-after: auto; }
.top { display: flex; justify-content: space-between; align-items: baseline; gap: 16px; margin-bottom: 12px; }
.eyebrow { margin: 0; font-size: 10.5px; font-weight: 600; letter-spacing: .08em; text-transform: uppercase; color: #6b7280; }
h2 { margin: 2px 0 0; font-size: 22px; font-weight: 650; letter-spacing: -.005em; color: #0b0f19; }
.sub { margin: 3px 0 0; font-size: 12px; color: #6b7280; }
.content { flex: 1; display: flex; flex-direction: column; gap: 12px; min-height: 0; }
.kpis { display: grid; gap: 10px; }
.k3 { grid-template-columns: repeat(3, 1fr); } .k4 { grid-template-columns: repeat(4, 1fr); } .k5 { grid-template-columns: repeat(5, 1fr); }
.k6 { grid-template-columns: repeat(6, 1fr); } .k8 { grid-template-columns: repeat(8, 1fr); }
.kpi { background: #fff; border: 1px solid #e5e7eb; border-radius: 12px; padding: 11px 14px; display: flex; flex-direction: column; }
.kpi-label { flex: 1; }
.kpi-label { margin: 0 0 6px; font-size: 9.5px; font-weight: 600; letter-spacing: .06em; text-transform: uppercase; color: #6b7280; }
.kpi-value { margin: 0; font-size: 25px; font-weight: 650; line-height: 1.1; letter-spacing: -.01em; white-space: nowrap; color: #0b0f19; }
.k8 .kpi-value { font-size: 22px; } .k8 .kpi { padding: 10px 12px; }
.kpi-value.good { color: #067a3a; }
.kpi-sub { margin: 5px 0 0; font-size: 10.5px; color: #6b7280; }
.kpi-sub.bad { color: #b42318; }
.row { display: flex; gap: 12px; align-items: stretch; }
.col { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 12px; }
.col > .card { flex: 1; }
.stack > .card { flex: 0 0 auto; }
.card { background: #fff; border: 1px solid #e5e7eb; border-radius: 12px; padding: 13px 16px; min-width: 0; }
.card h3 { margin: 0; font-size: 13.5px; font-weight: 600; color: #0b0f19; }
.card .cap { margin: 2px 0 8px; font-size: 10.5px; color: #6b7280; }
.card svg { display: block; width: 100%; height: auto; margin-top: 6px; }
.card.mt { margin-top: 0; }
.badge { display: inline-block; margin-left: 8px; padding: 1px 7px; font-size: 9.5px; font-weight: 500; border-radius: 999px; background: #fff7e6; color: #8a5a00; border: 1px solid #f5d9a8; vertical-align: 2px; }
.legend { display: flex; flex-wrap: wrap; gap: 2px 14px; list-style: none; padding: 0; margin: 4px 0 0; font-size: 10.5px; color: #4b5563; }
.legend li { display: inline-flex; align-items: center; gap: 5px; }
.legend i { display: inline-block; width: 9px; height: 9px; border-radius: 3px; }
.callout { background: #111827; color: #fff; border-radius: 12px; padding: 18px 20px; display: flex; flex-direction: column; justify-content: center; gap: 6px; }
.callout-label { margin: 0; font-size: 9.5px; font-weight: 600; letter-spacing: .06em; text-transform: uppercase; color: #9ca3af; }
.callout-text { margin: 0; font-size: 17px; line-height: 1.4; font-weight: 500; }
.callout-text b { font-weight: 700; }
svg .ax { stroke: #d1d5db; stroke-width: 1; }
svg .gr { stroke: #eef0f3; stroke-width: 1; }
svg .tk { fill: #6b7280; font-size: 11px; font-family: 'Segoe UI', sans-serif; }
svg .yl { fill: #374151; font-size: 12px; font-family: 'Segoe UI', sans-serif; }
svg .vl { fill: #111827; font-size: 12px; font-weight: 600; font-family: 'Segoe UI', sans-serif; }
table { width: 100%; border-collapse: collapse; font-size: 11.5px; margin-top: 8px; }
th, td { padding: 7px 10px; text-align: left; border-bottom: 1px solid #eef0f3; vertical-align: top; }
th { background: #f9fafb; font-size: 9.5px; font-weight: 600; letter-spacing: .05em; text-transform: uppercase; color: #6b7280; white-space: nowrap; }
td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
tfoot td { font-weight: 600; background: #f9fafb; border-bottom: 0; }
.compact td { padding: 4px 10px; }
.compact th { padding: 5px 10px; }
.hl { list-style: none; margin: 8px 0 0; padding: 0; display: grid; gap: 8px; }
.hl li { padding: 9px 12px; border-radius: 9px; background: #f9fafb; border: 1px solid #eef0f3; font-size: 11.5px; color: #374151; }
.hl b { display: block; margin-bottom: 1px; font-size: 11px; font-weight: 600; color: #111827; }
.foot { margin: 0; font-size: 10px; color: #6b7280; line-height: 1.5; }
.pfoot { position: absolute; left: 12mm; right: 12mm; bottom: 5mm; display: flex; justify-content: space-between; font-size: 9px; color: #9ca3af; }
.cover { background: #111827; color: #fff; justify-content: space-between; padding: 22mm 24mm 16mm; }
.cover .eyebrow { color: #9ca3af; }
.cover h1 { margin: 6px 0 0; font-size: 46px; font-weight: 650; letter-spacing: -.015em; }
.cover .period { margin: 8px 0 0; font-size: 16px; color: #d1d5db; }
.toc { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(5, 1fr); gap: 12px; }
.toc li { border-top: 2px solid #374151; padding-top: 10px; font-size: 14px; font-weight: 500; }
.toc li span { display: block; margin-top: 2px; font-size: 11px; color: #9ca3af; font-weight: 400; }
"""

PDF_NAME = 'Jan-Dec_2026_reports.pdf'

WEB_CSS = """
[hidden] { display: none !important; }
body { background: #f4f5f7; font-size: 13px; }
.wrap { max-width: 1280px; margin: 0 auto; padding: 0 28px; }
.hdr { background: #fff; border-bottom: 1px solid #e5e7eb; position: sticky; top: 0; z-index: 5; }
.hdr-in { display: flex; justify-content: space-between; align-items: flex-end; gap: 16px; padding-top: 18px; padding-bottom: 12px; }
.hdr h1 { margin: 2px 0 0; font-size: 24px; font-weight: 650; letter-spacing: -.01em; color: #0b0f19; }
.dl { display: inline-flex; align-items: center; gap: 8px; padding: 9px 16px; border-radius: 999px; background: #111827; color: #fff; text-decoration: none; font-weight: 600; font-size: 13px; white-space: nowrap; }
.dl:hover { background: #374151; }
.dl svg { width: 15px; height: 15px; }
.tabs { display: flex; gap: 6px; padding-bottom: 14px; overflow-x: auto; }
.tabs button { font: inherit; font-size: 13px; font-weight: 500; padding: 7px 15px; border-radius: 999px; border: 1px solid #e5e7eb; background: #fff; color: #374151; cursor: pointer; white-space: nowrap; }
.tabs button:hover { border-color: #9ca3af; }
.tabs button[aria-selected="true"] { background: #111827; color: #fff; border-color: #111827; }
.tabs button:focus-visible, .dl:focus-visible { outline: 2px solid #257de0; outline-offset: 2px; }
main.wrap { padding-top: 22px; padding-bottom: 48px; }
.sec-head { margin-bottom: 14px; }
.sec .content { display: flex; flex-direction: column; gap: 12px; }
.sec .content + .content { margin-top: 12px; }
#tip { position: fixed; z-index: 10; pointer-events: none; background: #111827; color: #fff; font-size: 12px; line-height: 1.35; padding: 6px 9px; border-radius: 6px; max-width: 300px; box-shadow: 0 4px 14px rgba(0,0,0,.18); }
[data-tip]:hover { opacity: .8; }
@media (max-width: 960px) {
  .row { flex-direction: column; }
  .row > .col { flex: none !important; }
  .k5, .k6, .k8 { grid-template-columns: repeat(3, 1fr); }
}
@media (max-width: 600px) {
  .wrap { padding: 0 14px; }
  .hdr-in { flex-direction: column; align-items: flex-start; }
  .k3, .k4, .k5, .k6, .k8 { grid-template-columns: repeat(2, 1fr); }
  .card { overflow-x: auto; }
  table { font-size: 11px; }
}
"""
WEB_JS = """
(function () {
  var tabs = Array.prototype.slice.call(document.querySelectorAll('[role=tab]'));
  function show(id, focus) {
    tabs.forEach(function (t) {
      var on = t.getAttribute('data-id') === id;
      t.setAttribute('aria-selected', on ? 'true' : 'false');
      t.tabIndex = on ? 0 : -1;
      document.getElementById('sec-' + t.getAttribute('data-id')).hidden = !on;
      if (on && focus) t.focus();
    });
  }
  tabs.forEach(function (t, i) {
    t.addEventListener('click', function () {
      show(t.getAttribute('data-id'));
      history.replaceState(null, '', '#' + t.getAttribute('data-id'));
    });
    t.addEventListener('keydown', function (e) {
      var k = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0;
      if (!k) return;
      e.preventDefault();
      var n = tabs[(i + k + tabs.length) % tabs.length];
      show(n.getAttribute('data-id'), true);
      history.replaceState(null, '', '#' + n.getAttribute('data-id'));
    });
  });
  var h = location.hash.slice(1);
  if (tabs.some(function (t) { return t.getAttribute('data-id') === h; })) show(h);
  var tip = document.getElementById('tip');
  function move(e) {
    var el = e.target && e.target.closest ? e.target.closest('[data-tip]') : null;
    if (!el) { tip.hidden = true; return; }
    tip.textContent = el.getAttribute('data-tip');
    tip.hidden = false;
    var x = e.clientX + 14, y = e.clientY + 14, r = tip.getBoundingClientRect();
    if (x + r.width > window.innerWidth - 8) x = e.clientX - r.width - 14;
    if (y + r.height > window.innerHeight - 8) y = e.clientY - r.height - 14;
    tip.style.left = x + 'px'; tip.style.top = y + 'px';
  }
  document.addEventListener('pointermove', move);
  document.addEventListener('pointerdown', move);
  window.addEventListener('scroll', function () { tip.hidden = true; }, { passive: true });
})();
"""
SEC_IDS = {'Sales · Brand revenue': 'brands', 'BRIX partners': 'partners', 'Employee engagement': 'engagement', 'Learning': 'learning', 'Recruitment': 'recruitment'}

if '--web' in sys.argv:
    order, groups = [], {}
    for sec, sub, body, cont in pages:
        if sec not in groups:
            order.append(sec); groups[sec] = {'sub': sub, 'bodies': []}
        groups[sec]['bodies'].append(body)
    dl_icon = '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><path d="M8 2v8m0 0L4.5 6.5M8 10l3.5-3.5M2.5 13.5h11" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    out = ['<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">',
           '<meta name="viewport" content="width=device-width, initial-scale=1">',
           '<meta name="robots" content="noindex, nofollow">',
           '<title>Jan–Dec 2026 reports</title>',
           '<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 16 16%22%3E%3Crect width=%2216%22 height=%2216%22 rx=%223%22 fill=%22%23111827%22/%3E%3Cpath d=%22M4 12V8m4 4V5m4 7V9%22 stroke=%22white%22 stroke-width=%221.8%22 stroke-linecap=%22round%22/%3E%3C/svg%3E">',
           f'<style>{CSS}{WEB_CSS}</style></head><body>',
           '<header class="hdr"><div class="wrap hdr-in"><div><p class="eyebrow">Annual reports · January – December 2026</p><h1>Jan–Dec 2026 reports</h1></div>',
           f'<a class="dl" href="{PDF_NAME}" download>{dl_icon}Download PDF</a></div>',
           '<nav class="wrap tabs" role="tablist" aria-label="Reports">']
    for k, sec in enumerate(order):
        sid = SEC_IDS[sec]
        out.append(f'<button type="button" role="tab" id="tab-{sid}" data-id="{sid}" aria-controls="sec-{sid}" aria-selected="{"true" if k == 0 else "false"}" tabindex="{0 if k == 0 else -1}">{esc(sec)}</button>')
    out.append('</nav></header><main class="wrap">')
    for k, sec in enumerate(order):
        sid = SEC_IDS[sec]; g = groups[sec]
        s_ = f'<p class="sub">{g["sub"]}</p>' if g['sub'] else ''
        contents = ''.join(f'<div class="content">{b}</div>' for b in g['bodies'])
        out.append(f'<section class="sec" id="sec-{sid}" role="tabpanel" aria-labelledby="tab-{sid}"{"" if k == 0 else " hidden"}>'
                   f'<div class="sec-head"><h2>{esc(sec)}</h2>{s_}</div>{contents}</section>')
    out.append(f'</main><div id="tip" role="tooltip" hidden></div><script>{WEB_JS}</script></body></html>')
    with open(OUT, 'w', encoding='utf-8') as f:
        f.write(''.join(out))
    print('website written', OUT)
    sys.exit(0)

out = ['<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Jan–Dec 2026 reports</title>',
       f'<style>{CSS}</style></head><body>']
total = len(pages) + 1
toc = ''.join(f'<li>{esc(s)}<span>Page {p}</span></li>' for s, p in sections)
out.append('<section class="page cover"><div><p class="eyebrow">Annual reports</p><h1>Jan–Dec 2026 reports</h1>'
           '<p class="period">January – December 2026</p></div>'
           f'<ul class="toc">{toc}</ul></section>')
for i, (sec, sub, body, cont) in enumerate(pages):
    pno = i + 2
    s = f'<p class="sub">{sub}</p>' if sub else ''
    out.append(f'<section class="page"><div class="top"><div><p class="eyebrow">Jan–Dec 2026 reports</p><h2>{esc(sec)}{" (continued)" if cont else ""}</h2>{s}</div></div>'
               f'<div class="content">{body}</div>'
               f'<div class="pfoot"><span>Jan–Dec 2026 reports · {esc(sec)}</span><span>Page {pno} of {total}</span></div></section>')
out.append('</body></html>')
with open(OUT, 'w', encoding='utf-8') as f:
    f.write(''.join(out))
print('pages', total, 'written', OUT)
