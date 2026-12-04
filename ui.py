"""Visual layer: palette, CSS, cards, chips and Altair charts. Colours come from the CareerForge AI logo."""
import altair as alt
import pandas as pd
import streamlit as st

NAVY, TEAL, ORANGE = "#14396A", "#0A8F9E", "#F58A1F"
INK, MUTED, LINE, TRACK = "#14284B", "#5B6B86", "#E3EAF3", "#E6ECF4"
GREEN, RED = "#1B9E5A", "#E4572E"
BAND_COLOR = {"Early Stage": RED, "Developing": ORANGE, "Nearly Ready": TEAL, "Placement Ready": GREEN}

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"], .stApp {{ font-family: 'Inter', system-ui, sans-serif; }}
.stApp {{ background: #F5F8FC; }}
#MainMenu, footer, header[data-testid="stHeader"] {{ visibility: hidden; height: 0; }}
.block-container {{ padding-top: 1.2rem; padding-bottom: 3rem; max-width: 1280px; }}
h1, h2, h3 {{ color: {INK}; letter-spacing: -0.01em; font-weight: 700; }}
h3 {{ font-size: 1.15rem; }}

/* sidebar */
section[data-testid="stSidebar"] {{ background: #FFFFFF; border-right: 1px solid {LINE}; }}
section[data-testid="stSidebar"] .block-container {{ padding-top: 1rem; }}

/* hero */
.hero {{ background: linear-gradient(120deg, {NAVY} 0%, #1B5C8F 55%, {TEAL} 100%); color: #fff; border-radius: 20px;
  padding: 26px 30px; margin-bottom: 18px; display: flex; align-items: center; justify-content: space-between; gap: 18px;
  box-shadow: 0 10px 30px rgba(20,57,106,.18); }}
.hero h1 {{ color: #fff; margin: 0; font-size: 1.7rem; font-weight: 800; }}
.hero p {{ margin: 6px 0 0; opacity: .9; font-size: .98rem; }}
.pill {{ display: inline-block; padding: 4px 12px; border-radius: 999px; font-size: .78rem; font-weight: 600;
  background: rgba(255,255,255,.18); color: #fff; margin: 10px 8px 0 0; }}
.hero-badge {{ background: #fff; color: {INK}; border-radius: 16px; padding: 12px 20px; text-align: center; min-width: 150px; }}
.hero-badge b {{ font-size: 1.9rem; display: block; line-height: 1.1; }}
.hero-badge span {{ font-size: .8rem; font-weight: 600; }}

/* cards */
.kpi {{ background: #fff; border: 1px solid {LINE}; border-radius: 16px; padding: 16px 18px; box-shadow: 0 2px 10px rgba(20,40,75,.05); }}
.kpi .l {{ color: {MUTED}; font-size: .78rem; font-weight: 600; text-transform: uppercase; letter-spacing: .05em; }}
.kpi .v {{ color: {INK}; font-size: 1.8rem; font-weight: 800; line-height: 1.2; margin-top: 4px; }}
.kpi .s {{ color: {MUTED}; font-size: .82rem; margin-top: 2px; }}
.kpi .bar {{ height: 7px; border-radius: 99px; background: {TRACK}; margin-top: 10px; overflow: hidden; }}
.kpi .bar > i {{ display: block; height: 100%; border-radius: 99px; }}
.step {{ background: #fff; border: 1px solid {LINE}; border-radius: 16px; padding: 18px; height: 100%; box-shadow: 0 2px 10px rgba(20,40,75,.05); }}
.step .n {{ width: 32px; height: 32px; border-radius: 10px; background: {ORANGE}; color: #fff; font-weight: 800;
  display: flex; align-items: center; justify-content: center; margin-bottom: 10px; }}
.step b {{ color: {INK}; }} .step p {{ color: {MUTED}; font-size: .9rem; margin: 4px 0 0; }}
.chip {{ display: inline-block; padding: 5px 12px; border-radius: 999px; font-size: .82rem; font-weight: 600; margin: 3px 6px 3px 0; }}
.chip.ok {{ background: #E3F5EC; color: #11713F; }}
.chip.miss {{ background: #FDEBD7; color: #A85A0A; }}
.chip.must {{ background: #FBE3DC; color: #B13A1B; }}
.chip.kw {{ background: #E1F3F5; color: #07707C; }}
.chk {{ display: flex; gap: 10px; align-items: flex-start; padding: 7px 0; border-bottom: 1px solid {LINE}; font-size: .93rem; color: {INK}; }}
.chk:last-child {{ border-bottom: 0; }}
.chk .m {{ font-weight: 800; width: 20px; }}
.sec {{ color: {INK}; font-weight: 700; font-size: 1.05rem; margin: 6px 0 8px; }}

/* tabs as pills */
.stTabs [data-baseweb="tab-list"] {{ gap: 6px; background: #fff; padding: 6px; border-radius: 14px; border: 1px solid {LINE}; flex-wrap: wrap; }}
.stTabs [data-baseweb="tab"] {{ height: 40px; border-radius: 10px; padding: 0 18px !important; font-weight: 600; color: {MUTED}; background: transparent; white-space: nowrap; }}
.stTabs [aria-selected="true"] {{ background: {NAVY}; color: #fff !important; }}
.stTabs button[role="tab"] {{ padding: 8px 20px !important; min-width: 0 !important; }}
.stTabs [aria-selected="true"] p {{ color: #fff !important; }}
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] {{ display: none; }}

/* controls */
.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {{ border-radius: 12px; font-weight: 600; border: 1px solid {LINE}; }}
.stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"] {{ background: {ORANGE}; border-color: {ORANGE}; color: #fff; }}
.stButton > button[kind="primary"]:hover, .stFormSubmitButton > button[kind="primary"]:hover {{ background: #E07A12; border-color: #E07A12; }}
[data-testid="stExpander"] {{ background: #fff; border: 1px solid {LINE}; border-radius: 14px; }}
[data-testid="stVerticalBlockBorderWrapper"] {{ border-radius: 16px; }}
[data-testid="stFileUploader"] section {{ border-radius: 14px; border: 2px dashed #B9C7DA; background: #fff; }}
.stDataFrame {{ border-radius: 12px; overflow: hidden; }}
[data-testid="stChatMessage"] {{ background: #fff; border: 1px solid {LINE}; border-radius: 14px; }}

/* Improve text readability across Streamlit widgets */



/* =====================================
   GLOBAL TEXT READABILITY FIX
   ===================================== */

/* Main headings and regular text */
.stApp [data-testid="stMarkdownContainer"] p,
.stApp [data-testid="stMarkdownContainer"] li,
.stApp [data-testid="stMarkdownContainer"] h1,
.stApp [data-testid="stMarkdownContainer"] h2,
.stApp [data-testid="stMarkdownContainer"] h3,
.stApp [data-testid="stMarkdownContainer"] h4,
.stApp [data-testid="stMarkdownContainer"] strong {
    color: #14284B !important;
}

/* Sidebar labels and descriptions */
section[data-testid="stSidebar"] label,
section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
section[data-testid="stSidebar"] [data-testid="stWidgetLabel"] * {
    color: #14284B !important;
}

/* Widget labels */
.stApp [data-testid="stWidgetLabel"] *,
.stApp [data-testid="stRadio"] label,
.stApp [data-testid="stCheckbox"] label {
    color: #14284B !important;
}

/* Captions and helper text */
.stApp [data-testid="stCaptionContainer"] *,
.stApp [data-testid="stMarkdownContainer"] small {
    color: #5B6B86 !important;
}

/* Navigation tabs */
.stTabs [data-baseweb="tab"] p {
    color: #5B6B86 !important;
}

.stTabs [aria-selected="true"] p {
    color: #FFFFFF !important;
}

/* Chatbot messages */
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] p,
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] li {
    color: #14284B !important;
}

/* Form inputs */
.stApp input,
.stApp textarea,
.stApp [data-baseweb="select"] *,
.stApp [data-baseweb="input"] * {
    color: #14284B !important;
}

/* Preserve white hero text */
.stApp .hero h1,
.stApp .hero p,
.stApp .hero .pill {
    color: #FFFFFF !important;
}

/* Preserve custom card colours */
.stApp .kpi .l,
.stApp .kpi .s,
.stApp .step p {
    color: #5B6B86 !important;
}

.stApp .kpi .v,
.stApp .step b,
.stApp .chk {
    color: #14284B !important;
}

</style>
"""


def inject():
    st.markdown(CSS, unsafe_allow_html=True)


def hero(title, subtitle, pills=(), badge=None, badge_color=TEAL):
    p = "".join(f'<span class="pill">{x}</span>' for x in pills)
    b = (f'<div class="hero-badge"><b style="color:{badge_color}">{badge[0]}</b><span>{badge[1]}</span></div>' if badge else "")
    st.markdown(f'<div class="hero"><div><h1>{title}</h1><p>{subtitle}</p>{p}</div>{b}</div>', unsafe_allow_html=True)


def kpi(col, label, value, sub="", pct=None, color=TEAL):
    bar = f'<div class="bar"><i style="width:{max(0, min(100, pct))}%;background:{color}"></i></div>' if pct is not None else ""
    col.markdown(f'<div class="kpi"><div class="l">{label}</div><div class="v">{value}</div><div class="s">{sub}</div>{bar}</div>',
                 unsafe_allow_html=True)


def chips(items, kind):
    if not items:
        return "<span style='color:#5B6B86'>none</span>"
    return "".join(f'<span class="chip {kind}">{i}</span>' for i in items)


def checklist(rows):
    html = "".join(
        f'<div class="chk"><span class="m" style="color:{GREEN if v >= 1 else (ORANGE if v > 0 else RED)}">'
        f'{"✓" if v >= 1 else ("•" if v > 0 else "✗")}</span><span>{lab}</span></div>' for lab, v in rows)
    st.markdown(f'<div class="kpi">{html}</div>', unsafe_allow_html=True)


def _cfg(c):
    return c.configure_axis(labelColor=MUTED, titleColor=MUTED, gridColor=TRACK, domain=False, labelFontSize=12) \
            .configure_view(strokeWidth=0).configure(background="transparent")


def hbar(data, color=TEAL, vmax=None, height=None, fmt=".0f"):
    df = pd.DataFrame({"label": list(data.keys()), "value": list(data.values())})
    h = height or max(120, 34 * len(df))
    base = alt.Chart(df).encode(y=alt.Y("label:N", sort="-x", title=None, axis=alt.Axis(labelLimit=220)))
    bars = base.mark_bar(cornerRadiusEnd=6, color=color, size=18).encode(
        x=alt.X("value:Q", title=None, scale=alt.Scale(domain=[0, vmax]) if vmax else alt.Undefined))
    txt = base.mark_text(align="left", dx=5, color=INK, fontSize=12, fontWeight=600).encode(x="value:Q", text=alt.Text("value:Q", format=fmt))
    st.altair_chart(_cfg((bars + txt).properties(height=h)), width="stretch")


def gauge(score, color, label, size=190):
    df = pd.DataFrame({"k": ["v", "r"], "v": [score, max(0, 100 - score)]})
    arc = alt.Chart(df).mark_arc(innerRadius=size * 0.36, outerRadius=size * 0.48, cornerRadius=8).encode(
        theta=alt.Theta("v:Q", stack=True), color=alt.Color("k:N", scale=alt.Scale(domain=["v", "r"], range=[color, TRACK]), legend=None),
        order=alt.Order("k:N", sort="descending"))
    t1 = alt.Chart(pd.DataFrame({"t": [f"{score:g}"]})).mark_text(fontSize=size * 0.2, fontWeight=800, color=INK, dy=-4).encode(text="t:N")
    t2 = alt.Chart(pd.DataFrame({"t": [label]})).mark_text(fontSize=12, fontWeight=600, color=color, dy=size * 0.12).encode(text="t:N")
    st.altair_chart(_cfg((arc + t1 + t2).properties(width=size, height=size)), width="content")


def grouped(df, cat, series_cols, colors):
    long = df.melt(id_vars=[cat], value_vars=series_cols, var_name="series", value_name="level")
    ch = alt.Chart(long).mark_bar(cornerRadiusEnd=5).encode(
        x=alt.X(f"{cat}:N", title=None, sort=list(df[cat]), axis=alt.Axis(labelAngle=-35, labelLimit=140)),
        xOffset="series:N", y=alt.Y("level:Q", title=None),
        color=alt.Color("series:N", scale=alt.Scale(domain=series_cols, range=colors), legend=alt.Legend(orient="top", title=None)))
    st.altair_chart(_cfg(ch.properties(height=300)), width="stretch")
