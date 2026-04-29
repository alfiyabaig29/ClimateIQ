from flask import Flask, render_template, request, jsonify, session, redirect, url_for, flash
import pandas as pd, json, os, hashlib, re, numpy as np
from datetime import datetime
import plotly.graph_objects as go
import plotly.utils

app = Flask(__name__)
app.secret_key = "climateiq_v3_2024"

BASE = os.path.dirname(os.path.abspath(__file__))

# ── Load Data ─────────────────────────────────────────────────────────────
df = pd.read_csv(os.path.join(BASE, "climate_clean.csv"))
YCOLS = sorted([c for c in df.columns if re.match(r'^\d{4}$', str(c))], key=int)
Y0, YN = int(YCOLS[0]), int(YCOLS[-1])

# Melt once
df_long = df.melt(id_vars=["Country","ISO2","ISO3"], value_vars=YCOLS, var_name="Year", value_name="Temp")
df_long["Year"] = df_long["Year"].astype(int)
df_long["Temp"] = pd.to_numeric(df_long["Temp"], errors="coerce")

# Real countries only (have ISO2)
REAL = df[df["ISO2"].notna() & (df["ISO2"].astype(str).str.strip() != "")].copy()
COUNTRIES = sorted(REAL["Country"].unique().tolist())
ISO3_TO_NAME = dict(zip(REAL["ISO3"].astype(str).str.strip(), REAL["Country"]))

# ── Helpers ───────────────────────────────────────────────────────────────
def rj(path, default): return json.load(open(path)) if os.path.exists(path) else default
def wj(path, d): json.dump(d, open(path,"w"), indent=2)
def hp(pw): return hashlib.sha256(pw.encode()).hexdigest()

def add_history(u, role, txt):
    h = rj(os.path.join(BASE,"chat_history.json"), {})
    if u not in h: h[u] = []
    h[u].append({"role": role, "text": txt, "ts": datetime.now().isoformat()})
    wj(os.path.join(BASE,"chat_history.json"), h)

# ── Auth ──────────────────────────────────────────────────────────────────
@app.route("/")
def index():
    if "user" not in session: return redirect(url_for("login"))
    return render_template("index.html", username=session["user"],
        countries=COUNTRIES, y0=Y0, yn=YN, total=len(COUNTRIES))

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        u = load_users()
        nm, pw = request.form["username"].strip(), request.form["password"]
        if nm in u:
            stored = u[nm].get("pw") or u[nm].get("password", "")
            if stored == hp(pw):
                session["user"] = nm
                return redirect(url_for("index"))
        flash("Wrong username or password", "error")
    return render_template("login.html")

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        u = load_users()
        nm = request.form["username"].strip()
        pw, cpw = request.form["password"], request.form["confirm_password"]
        email = request.form.get("email","").strip()
        if len(nm) < 3: flash("Username needs 3+ characters","error")
        elif nm in u: flash("Username already taken","error")
        elif pw != cpw: flash("Passwords don't match","error")
        elif len(pw) < 6: flash("Password needs 6+ characters","error")
        else:
            u[nm] = {"pw": hp(pw), "email": email, "joined": datetime.now().isoformat()}
            wj(os.path.join(BASE,"users.json"), u)
            flash("Account created! Sign in now.","success")
            return redirect(url_for("login"))
    return render_template("register.html")

def load_users(): return rj(os.path.join(BASE,"users.json"), {})

@app.route("/logout")
def logout():
    session.clear(); return redirect(url_for("login"))

# ── API ───────────────────────────────────────────────────────────────────
@app.route("/api/chat", methods=["POST"])
def chat():
    if "user" not in session: return jsonify({"error":"auth"}), 401
    q = (request.json or {}).get("query","").strip()
    if not q: return jsonify({"error":"empty"}), 400
    add_history(session["user"], "user", q)
    res = process_query(q)
    add_history(session["user"], "bot", res.get("text",""))
    return jsonify(res)

@app.route("/api/history")
def history():
    if "user" not in session: return jsonify([])
    return jsonify(rj(os.path.join(BASE,"chat_history.json"), {}).get(session["user"], []))

@app.route("/api/clear_history", methods=["POST"])
def clear_history():
    if "user" not in session: return jsonify({"ok": False})
    h = rj(os.path.join(BASE,"chat_history.json"), {})
    h[session["user"]] = []
    wj(os.path.join(BASE,"chat_history.json"), h)
    return jsonify({"ok": True})

@app.route("/api/map_data")
def map_data():
    year = request.args.get("year", YN, type=int)
    sub = df_long[df_long["Year"] == year].copy()
    sub = sub[sub["ISO3"].notna() & (sub["ISO3"].astype(str).str.len() == 3)]
    grp = sub.groupby("ISO3")["Temp"].mean().dropna().reset_index()
    return jsonify([{"iso3": r["ISO3"], "temp": round(float(r["Temp"]),3)} for _,r in grp.iterrows()])

@app.route("/api/country_by_iso3")
def country_by_iso3():
    return jsonify({"country": ISO3_TO_NAME.get(request.args.get("iso3","").upper().strip())})

@app.route("/api/country_detail")
def country_detail():
    c   = request.args.get("country","")
    yr  = request.args.get("year", YN, type=int)
    rows = df_long[df_long["Country"] == c].dropna(subset=["Temp"])
    if rows.empty: return jsonify({"error": "not found"})

    def mean_yr(y):
        v = rows[rows["Year"]==y]["Temp"]
        return float(v.mean()) if not v.empty else None

    latest   = mean_yr(yr)
    earliest = mean_yr(Y0)
    peak_row = rows.loc[rows["Temp"].idxmax()]
    cold_row = rows.loc[rows["Temp"].idxmin()]
    change   = round(latest - earliest, 3) if (latest is not None and earliest is not None) else None

    # Trend rate (°C per year)
    z = float(np.polyfit(rows["Year"], rows["Temp"], 1)[0])

    # Decade averages
    decade_avgs = {}
    for d in range(1960, 2030, 10):
        sl = rows[(rows["Year"]>=d)&(rows["Year"]<d+10)]["Temp"]
        if not sl.empty:
            decade_avgs[f"{d}s"] = round(float(sl.mean()), 3)

    # Global rank for selected year
    yr_global = df_long[(df_long["Year"]==yr) & df_long["ISO2"].notna()].dropna(subset=["Temp"])
    yr_sorted = yr_global.sort_values("Temp", ascending=False).reset_index(drop=True)
    rank_row  = yr_sorted[yr_sorted["Country"]==c]
    rank      = int(rank_row.index[0]) + 1 if not rank_row.empty else None
    total_r   = len(yr_sorted)

    # Consecutive years above 1.5°C
    above15 = int((rows["Temp"] >= 1.5).sum())

    # Recent acceleration: compare last-10-yr avg vs first-10-yr avg
    early10 = rows[rows["Year"] <= Y0+9]["Temp"].mean()
    late10  = rows[rows["Year"] >= YN-9]["Temp"].mean()
    accel   = round(float(late10 - early10), 3) if not (pd.isna(early10) or pd.isna(late10)) else None

    return jsonify({
        "country": c, "year": yr,
        "temp": round(latest, 3) if latest is not None else None,
        "change": change,
        "peak_year": int(peak_row["Year"]),
        "peak_temp": round(float(peak_row["Temp"]), 3),
        "coldest_year": int(cold_row["Year"]),
        "coldest_temp": round(float(cold_row["Temp"]), 3),
        "baseline_temp": round(earliest, 3) if earliest is not None else None,
        "trend_rate": round(z, 4),
        "decade_avgs": decade_avgs,
        "rank": rank,
        "total_countries": total_r,
        "years_above_15": above15,
        "acceleration": accel,
    })

@app.route("/api/stats")
def stats():
    latest = df_long[(df_long["Year"]==YN) & df_long["ISO2"].notna()].dropna(subset=["Temp"])
    trend = df_long.groupby("Year")["Temp"].mean().reset_index()
    rate = float(np.polyfit(trend["Year"], trend["Temp"], 1)[0])
    return jsonify({
        "avg": round(float(latest["Temp"].mean()), 2),
        "hottest": latest.loc[latest["Temp"].idxmax(), "Country"],
        "hottest_val": round(float(latest["Temp"].max()), 2),
        "rate": round(rate, 4),
        "above15": int((latest["Temp"] >= 1.5).sum()),
        "total": len(COUNTRIES)
    })

# ── Charts ────────────────────────────────────────────────────────────────
P = ["#7d9e8c","#b05040","#9ec5b0","#c5bcab","#8e7060","#7a9e88","#a09080","#86b09a","#c0aa90","#6e8e7c"]

def L(title="", h=420):
    return dict(
        title=dict(text=title, font=dict(size=14, color="#ccc8bc", family="'Outfit',sans-serif"), x=0.0, xanchor="left", pad=dict(l=10)),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(27,38,32,0.92)",
        font=dict(family="'Outfit',sans-serif", color="#ccc8bc", size=12),
        height=h,
        margin=dict(l=58, r=22, t=52, b=50),
        xaxis=dict(gridcolor="rgba(255,255,255,0.05)", zerolinecolor="rgba(255,255,255,0.08)",
                   linecolor="rgba(255,255,255,0.08)", tickfont=dict(color="#7a8a78", size=11), title_font=dict(color="#8a9a84")),
        yaxis=dict(gridcolor="rgba(255,255,255,0.05)", zerolinecolor="rgba(255,255,255,0.08)",
                   linecolor="rgba(255,255,255,0.08)", tickfont=dict(color="#7a8a78", size=11), title_font=dict(color="#8a9a84")),
        legend=dict(bgcolor="rgba(255,255,255,0.03)", bordercolor="rgba(255,255,255,0.07)",
                    borderwidth=1, font=dict(color="#8a9a84", size=11)),
        hoverlabel=dict(bgcolor="#1e2e28", bordercolor="rgba(125,158,140,0.5)",
                        font=dict(color="#c9d8f0", size=12, family="'Outfit',sans-serif"))
    )

def fj(fig): return json.loads(plotly.utils.PlotlyJSONEncoder().encode(fig))

# ── chart: global trend ──
def chart_global():
    g = df_long.groupby("Year")["Temp"].mean().reset_index()
    z = np.polyfit(g["Year"], g["Temp"], 1); p = np.poly1d(z)
    yy = g["Year"].tolist(); tt = g["Temp"].round(3).tolist()
    fig = go.Figure()
    # zero line
    fig.add_hline(y=0, line_color="rgba(255,255,255,0.1)", line_width=1, line_dash="dot")
    fig.add_hline(y=1.5, line_color="rgba(255,180,0,0.35)", line_width=1.5, line_dash="dash",
        annotation_text="1.5°C Paris Target", annotation_font=dict(color="#c5bcab", size=11), annotation_position="top right")
    # fill below curve
    fig.add_trace(go.Scatter(x=yy, y=tt, mode="lines", name="Global Average",
        line=dict(color="#7d9e8c", width=3),
        fill="tozeroy", fillcolor="rgba(125,158,140,0.08)",
        hovertemplate="<b>%{x}</b>: %{y:.3f}°C<extra></extra>"))
    # trend
    fig.add_trace(go.Scatter(x=yy, y=list(np.round(p(g["Year"]),3)),
        mode="lines", name=f"Trend +{z[0]:.4f}°C/yr",
        line=dict(color="#b07060", width=2, dash="dash"),
        hovertemplate="Trend: %{y:.3f}°C<extra></extra>"))
    # 2024 star
    fig.add_trace(go.Scatter(x=[YN], y=[round(float(g[g["Year"]==YN]["Temp"].values[0]),3)],
        mode="markers+text", showlegend=False,
        marker=dict(color="#c5bcab", size=14, symbol="star", line=dict(color="#000",width=1)),
        text=["▲ 2024"], textposition="top right", textfont=dict(color="#c5bcab", size=12),
        hovertemplate="2024: %{y:.3f}°C<extra></extra>"))
    lo = L("🌍  Global Surface Temperature Change — 1961 to 2024")
    lo["xaxis"]["title"] = "Year"; lo["yaxis"]["title"] = "Temp Change (°C)"
    lo["hovermode"] = "x unified"
    fig.update_layout(lo)
    v0 = round(float(g.iloc[0]["Temp"]),2); vN = round(float(g.iloc[-1]["Temp"]),2)
    pct_above = round(len(g[g["Temp"]>=1.5])/len(g)*100)
    return {"chart": fj(fig), "text": f"🌍 **Global Warming Overview**\n\nThe planet has warmed from **{v0}°C** in {Y0} to **{vN}°C** in {YN} — a total rise of **+{round(vN-v0,2)}°C**.\n\nWarming rate: **+{z[0]:.4f}°C per year**. At this pace, every decade adds ~{round(z[0]*10,2)}°C.\n\n**{pct_above}%** of years since 1961 have already exceeded the 1.5°C Paris Agreement target."}

# ── chart: country trend ──
def chart_country(country):
    rows = df_long[df_long["Country"]==country].sort_values("Year").dropna(subset=["Temp"])
    if rows.empty: return {"chart": None, "text": f"❌ No data found for **{country}**.\n\nCheck the spelling or use the country search in the sidebar."}
    yy = rows["Year"].tolist(); tt = rows["Temp"].round(3).tolist()
    z = np.polyfit(yy, tt, 1); p = np.poly1d(z)
    peak = rows.loc[rows["Temp"].idxmax()]
    fig = go.Figure()
    fig.add_hline(y=0, line_color="rgba(255,255,255,0.1)", line_width=1, line_dash="dot")
    fig.add_trace(go.Scatter(x=yy, y=tt, mode="lines+markers", name=country,
        line=dict(color="#9ec5b0", width=2.5), marker=dict(size=3.5, color="#9ec5b0"),
        fill="tozeroy", fillcolor="rgba(125,158,140,0.06)",
        hovertemplate="<b>%{x}</b>: %{y:.3f}°C<extra></extra>"))
    fig.add_trace(go.Scatter(x=yy, y=list(np.round(p(np.array(yy)),3)),
        mode="lines", name=f"Trend {'+' if z[0]>0 else ''}{z[0]:.4f}°C/yr",
        line=dict(color="#c5a870", width=1.5, dash="dash")))
    fig.add_annotation(x=int(peak["Year"]), y=float(peak["Temp"]),
        text=f"🔥 {float(peak['Temp']):.2f}°C", showarrow=True, arrowhead=2,
        arrowcolor="#b05040", font=dict(color="#b07060", size=11),
        bgcolor="rgba(20,32,26,0.95)", bordercolor="#8a7060", borderwidth=1, borderpad=5)
    lo = L(f"📈  {country} — Surface Temperature Change"); lo["xaxis"]["title"]="Year"; lo["yaxis"]["title"]="Temp Change (°C)"
    fig.update_layout(lo)
    old = round(float(rows.iloc[0]["Temp"]),2); new = round(float(rows.iloc[-1]["Temp"]),2)
    return {"chart": fj(fig), "text": f"📈 **{country}**\n\n• **{Y0}**: {old}°C → **{YN}**: {new}°C\n• Total change: **{'+' if new>old else ''}{round(new-old,2)}°C**\n• Peak: **{float(peak['Temp']):.2f}°C** in {int(peak['Year'])}\n• Trend: **{'+' if z[0]>0 else ''}{z[0]:.4f}°C/year**"}

# ── chart: compare ──
def chart_compare(cl):
    fig = go.Figure(); summaries = []; found = []
    for i, c in enumerate(cl[:8]):
        rows = df_long[df_long["Country"]==c].sort_values("Year").dropna(subset=["Temp"])
        if rows.empty: continue
        found.append(c)
        fig.add_trace(go.Scatter(x=rows["Year"].tolist(), y=rows["Temp"].round(3).tolist(),
            mode="lines", name=c, line=dict(color=P[i%len(P)], width=2.5),
            hovertemplate=f"<b>{c}</b> %{{x}}: %{{y:.3f}}°C<extra></extra>"))
        new = round(float(rows.iloc[-1]["Temp"]),2); old = round(float(rows.iloc[0]["Temp"]),2)
        summaries.append(f"**{c}**: {new}°C in {YN} (Δ {'+' if new>old else ''}{round(new-old,2)}°C)")
    if not found: return {"chart": None, "text": "❌ None of those countries were found. Please check the spelling."}
    lo = L(f"🔍  Comparison: {', '.join(found[:4])}{'…' if len(found)>4 else ''}")
    lo["xaxis"]["title"]="Year"; lo["yaxis"]["title"]="Temp Change (°C)"; lo["hovermode"]="x unified"
    fig.update_layout(lo)
    return {"chart": fj(fig), "text": f"🔍 **Country Comparison — {YN}:**\n\n" + "\n".join(f"• {s}" for s in summaries)}

# ── chart: top N ──
def chart_topn(n, year):
    real = df_long[(df_long["Year"]==year)].merge(REAL[["Country","ISO2"]], on="Country", how="inner")
    top = real.nlargest(n, "Temp")[["Country","Temp"]].dropna()
    if top.empty: return {"chart": None, "text": f"No data for {year}."}
    vals = top["Temp"].round(2).tolist(); names = top["Country"].tolist()
    colors = [f"hsl({max(0,220-i*22)},{75+i}%,{58-i*2}%)" for i in range(len(top))]
    fig = go.Figure(go.Bar(x=vals, y=names, orientation="h",
        marker=dict(color=colors, line=dict(color="rgba(255,255,255,0.06)", width=0.5)),
        text=[f" {v:.2f}°C" for v in vals], textposition="outside",
        textfont=dict(color="#c9d8f0", size=11),
        hovertemplate="<b>%{y}</b>: %{x:.3f}°C<extra></extra>"))
    lo = L(f"🏆  Top {n} Hottest Countries — {year}", h=max(420, n*44))
    lo["xaxis"]["title"]="Temp Change (°C)"; lo["yaxis"]["autorange"]="reversed"; lo["bargap"]=0.25
    fig.update_layout(lo)
    t1 = top.iloc[0]
    return {"chart": fj(fig), "text": f"🏆 **Top {n} Hottest Countries in {year}:**\n\nThe hottest was **{t1['Country']}** at **+{t1['Temp']:.2f}°C** above baseline.\n\n" + "\n".join(f"**#{i+1}** {r['Country']} — {r['Temp']:.2f}°C" for i,(_,r) in enumerate(top.head(5).iterrows()))}

# ── chart: biggest change ──
def chart_biggest(n=10):
    f = df_long[df_long["Year"]==Y0].groupby("Country")["Temp"].mean()
    l = df_long[df_long["Year"]==YN].groupby("Country")["Temp"].mean()
    d = (l - f).dropna().nlargest(n).reset_index(); d.columns = ["Country","Change"]
    colors = [f"hsl({max(0,18-i*2)},{85}%,{55-i}%)" for i in range(len(d))]
    fig = go.Figure(go.Bar(x=d["Change"].round(2).tolist(), y=d["Country"].tolist(),
        orientation="h", marker=dict(color=colors, line=dict(color="rgba(255,255,255,0.06)",width=0.5)),
        text=[f" +{v:.2f}°C" for v in d["Change"]], textposition="outside",
        textfont=dict(color="#c9d8f0",size=11),
        hovertemplate="<b>%{y}</b>: +%{x:.3f}°C<extra></extra>"))
    lo = L(f"🔥  Biggest Warming Since {Y0}", h=max(420, n*44))
    lo["xaxis"]["title"]=f"Change {Y0}→{YN} (°C)"; lo["yaxis"]["autorange"]="reversed"; lo["bargap"]=0.25
    fig.update_layout(lo)
    t1 = d.iloc[0]
    return {"chart": fj(fig), "text": f"🔥 **Countries That Warmed Most Since {Y0}:**\n\n**{t1['Country']}** tops the list with **+{t1['Change']:.2f}°C** total warming over 63 years.\n\n" + "\n".join(f"**#{i+1}** {r['Country']} — +{r['Change']:.2f}°C" for i,(_,r) in enumerate(d.head(5).iterrows()))}

# ── chart: statistics ──
def chart_stats():
    latest = df_long[(df_long["Year"]==YN) & df_long["ISO2"].notna()].dropna(subset=["Temp"])
    mean_v = float(latest["Temp"].mean())
    fig = go.Figure()
    fig.add_trace(go.Histogram(x=latest["Temp"].round(2).tolist(), nbinsx=35,
        marker=dict(color="rgba(125,158,140,0.5)", line=dict(color="#7d9e8c",width=0.8)), name="Countries"))
    fig.add_vline(x=mean_v, line_dash="dash", line_color="#ff4d6d", line_width=2,
        annotation_text=f"  Mean {mean_v:.2f}°C", annotation_font=dict(color="#b07060",size=12))
    fig.add_vline(x=1.5, line_dash="dot", line_color="#ffd43b", line_width=1.5,
        annotation_text="  1.5°C Target", annotation_font=dict(color="#c5bcab",size=11))
    lo = L(f"📊  Temperature Distribution — {YN}")
    lo["xaxis"]["title"]="Temperature Change (°C)"; lo["yaxis"]["title"]="Number of Countries"; lo["bargap"]=0.06
    fig.update_layout(lo)
    mx = latest.loc[latest["Temp"].idxmax()]; mn = latest.loc[latest["Temp"].idxmin()]
    pct = round(len(latest[latest["Temp"]>=1.5])/len(latest)*100,1)
    return {"chart": fj(fig), "text": f"📊 **Global Stats — {YN}:**\n\n• Mean warming: **{mean_v:.2f}°C**\n• Hottest: **{mx['Country']}** — {mx['Temp']:.2f}°C\n• Least: **{mn['Country']}** — {mn['Temp']:.2f}°C\n• Std Dev: **{latest['Temp'].std():.2f}°C**\n• **{pct}%** of countries above 1.5°C Paris target ⚠️"}

# ── chart: heatmap ──
def chart_heatmap():
    top20 = (df_long[df_long["Year"]==YN].merge(REAL[["Country","ISO2"]],on="Country",how="inner")
             .nlargest(20,"Temp")["Country"].tolist())
    decades, matrix = [], []
    for d in range(1960, 2030, 10):
        sl = df_long[(df_long["Year"]>=d)&(df_long["Year"]<d+10)&(df_long["Country"].isin(top20))]
        avg = sl.groupby("Country")["Temp"].mean()
        matrix.append([float(avg.get(c, np.nan)) for c in top20]); decades.append(f"{d}s")
    fig = go.Figure(go.Heatmap(z=list(map(list,zip(*matrix))), x=decades, y=top20,
        colorscale=[[0,"#1565c0"],[0.3,"#42a5f5"],[0.5,"#a5d6a7"],[0.65,"#fff176"],[0.82,"#ff7043"],[1,"#b71c1c"]],
        zmin=-0.5, zmax=3.5, hoverongaps=False,
        hovertemplate="<b>%{y}</b> · %{x}: <b>%{z:.2f}°C</b><extra></extra>",
        colorbar=dict(title=dict(text="°C Δ",font=dict(color="#c9d8f0")), tickfont=dict(color="#7a8a78"), thickness=14,
            bgcolor="rgba(8,14,32,0.9)", bordercolor="rgba(255,255,255,0.1)")))
    lo = L("🌡️  Warming Heatmap — Top 20 Countries by Decade", h=580)
    lo.pop("xaxis",None); lo.pop("yaxis",None)
    fig.update_layout(lo)
    return {"chart": fj(fig), "text": "🌡️ **Decade-by-Decade Warming Heatmap**\n\nThe 20 most-warmed countries, averaged by decade. 🔵 Blue = cooler, 🔴 Red = hotter.\n\nNotice how the entire grid turns dramatically redder from the **1990s onward** — a stark visual signature of accelerating climate change."}

# ── chart: scatter ──
def chart_scatter():
    y1 = df_long[df_long["Year"]==Y0].groupby("Country")["Temp"].mean()
    y2 = df_long[df_long["Year"]==YN].groupby("Country")["Temp"].mean()
    both = pd.concat([y1,y2],axis=1,keys=[str(Y0),str(YN)]).dropna()
    mn = float(both[str(Y0)].min())-0.3; mx = float(both[str(Y0)].max())+0.3
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[mn,mx],y=[mn,mx],mode="lines",showlegend=False,
        line=dict(color="rgba(255,255,255,0.12)",width=1,dash="dot"),hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=both[str(Y0)].round(3).tolist(), y=both[str(YN)].round(3).tolist(),
        mode="markers", text=both.index.tolist(), name="Countries",
        hovertemplate="<b>%{text}</b><br>"+str(Y0)+": %{x:.2f}°C → "+str(YN)+": %{y:.2f}°C<extra></extra>",
        marker=dict(size=9,opacity=0.8,color=both[str(YN)].tolist(),colorscale="RdYlBu_r",showscale=True,
            colorbar=dict(title=dict(text=str(YN),font=dict(color="#c9d8f0")),tickfont=dict(color="#7a8a78"),thickness=12),
            line=dict(color="rgba(255,255,255,0.12)",width=0.5))))
    lo = L(f"⚡  1961 vs 2024 — Has Warming Accelerated?")
    lo["xaxis"]["title"]=f"Temp Change in {Y0} (°C)"; lo["yaxis"]["title"]=f"Temp Change in {YN} (°C)"
    fig.update_layout(lo)
    above = int((both[str(YN)] > both[str(Y0)]).sum())
    return {"chart": fj(fig), "text": f"⚡ **Correlation: {Y0} vs {YN}**\n\nDots **above** the diagonal warmed more in {YN} than in {Y0}.\n\n**{above}/{len(both)} countries ({round(above/len(both)*100)}%)** have accelerated — almost universal warming since 1961."}

# ── NLP + routing ─────────────────────────────────────────────────────────
def find_countries(txt):
    found=[]; tl=txt.lower()
    for c in sorted(COUNTRIES, key=len, reverse=True):
        if c.lower() in tl and c not in found: found.append(c)
    return found

def find_one_country(txt):
    tl=txt.lower()
    for c in sorted(COUNTRIES, key=len, reverse=True):
        if c.lower() in tl: return c
    return None

def process_query(raw):
    q = raw.lower().strip()

    if any(w in q for w in ["help","what can","commands","guide","how do i","what do"]):
        return {"chart":None,"text":"**Welcome to ClimateIQ!** Here's what I can do:\n\n🌍 **Global Trend** — 'show global trend'\n📈 **Country Trend** — 'trend for India' / 'show Germany'\n🔍 **Compare** — 'compare India vs USA vs Brazil'\n🏆 **Top Hottest** — 'top 10 hottest in 2020'\n🔥 **Biggest Change** — 'which countries warmed most'\n📊 **Statistics** — 'show statistics'\n🌡️ **Heatmap** — 'show heatmap'\n⚡ **Correlation** — 'show scatter'\n\nOr use the **Quick Actions** buttons on the left sidebar! You can also click any country on the 🗺️ World Map."}

    if "global" in q or ("world" in q and ("trend" in q or "temp" in q or "warm" in q)):
        return chart_global()
    if "heatmap" in q or "heat map" in q:
        return chart_heatmap()
    if "scatter" in q or "correlation" in q:
        return chart_scatter()
    if "stat" in q or "distribution" in q or ("summary" in q and "countr" not in q):
        return chart_stats()

    m = re.search(r"top\s*(\d+)", q); n = int(m.group(1)) if m else 10
    yr_m = re.search(r"\b(19|20)\d{2}\b", q); yr = int(yr_m.group()) if yr_m else YN

    if "biggest" in q or "most" in q and "warm" in q or ("highest" in q and "change" in q):
        return chart_biggest(n)
    if "hot" in q or "warm" in q and "top" in q or "hottest" in q:
        if "change" in q or "since" in q: return chart_biggest(n)
        return chart_topn(n, yr)
    if "top" in q and ("countr" in q or "nation" in q):
        return chart_topn(n, yr)
    if "compare" in q or " vs " in q or " versus " in q:
        cl = find_countries(raw)
        if cl: return chart_compare(cl)
        return {"chart":None,"text":"Please name the countries! Example:\n\n**'Compare India vs China vs USA vs Russia'**\n\nOr use the **Compare Countries** button in the sidebar to pick them interactively."}
    country = find_one_country(raw)
    if country:
        return chart_country(country)
    return {"chart":None,"text":"I'm not sure what you're asking. Try:\n\n• **'Show global trend'**\n• **'Compare Brazil vs Australia'**\n• **'Top 5 hottest in 2023'**\n• **'Show heatmap'**\n\nType **'help'** to see all commands."}

if __name__ == "__main__":
    app.run(debug=True, port=5000)