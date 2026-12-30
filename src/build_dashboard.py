"""
Builds a standalone interactive BI Dashboard HTML from outputs/airport_servqual_summary.json
for both local inspection and GitHub Pages hosting (demos/airport_servqual.html).
"""
from __future__ import annotations

import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
SUMMARY_PATH = BASE_DIR / "outputs" / "airport_servqual_summary.json"
OUT_HTML = BASE_DIR / "outputs" / "airport_servqual_dashboard.html"


def build_html(summary: dict) -> str:
    data_json = json.dumps(summary, ensure_ascii=False)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Global Airport SERVQUAL BI Dashboard</title>
  <style>
    :root {{ --bg: #0f172a; --card: #1e293b; --border: #334155; --text: #f8fafc; --muted: #94a3b8; --accent: #38bdf8; --accent2: #f472b6; --good: #34d399; --bad: #f87171; }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; font-family: system-ui, -apple-system, sans-serif; background: var(--bg); color: var(--text); padding: 24px; }}
    .container {{ max-width: 1200px; margin: 0 auto; }}
    h1 {{ margin: 0 0 6px; font-size: 24px; }}
    .sub {{ color: var(--muted); font-size: 14px; margin-bottom: 20px; }}
    .kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 14px; margin-bottom: 20px; }}
    .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 16px; }}
    .kpi-label {{ font-size: 12px; color: var(--muted); text-transform: uppercase; }}
    .kpi-val {{ font-size: 24px; font-weight: 700; margin-top: 4px; color: var(--accent); }}
    .grid2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 20px; }}
    @media (max-width: 850px) {{ .grid2 {{ grid-template-columns: 1fr; }} }}
    select, input {{ background: var(--bg); color: var(--text); border: 1px solid var(--border); padding: 8px 10px; border-radius: 6px; font-size: 13px; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
    th, td {{ text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--border); }}
    th {{ color: var(--muted); font-weight: 600; cursor: pointer; }}
    .bar-row {{ display: flex; align-items: center; gap: 10px; margin: 8px 0; font-size: 13px; }}
    .bar-track {{ flex: 1; height: 10px; background: var(--bg); border-radius: 99px; overflow: hidden; }}
    .bar-fill {{ height: 100%; background: var(--accent); }}
    .pill-good {{ color: var(--good); font-weight: 600; }}
    .pill-bad {{ color: var(--bad); font-weight: 600; }}
  </style>
</head>
<body>
<div class="container">
  <h1>Global Airport Review SERVQUAL BI Dashboard</h1>
  <div class="sub">Hybrid Local NLP + DuckDB Advanced SQL + Logistic Driver Analysis across 17,721 Skytrax reviews (741 airports; 221 hubs with 20+ reviews)</div>

  <div class="kpis">
    <div class="card"><div class="kpi-label">Total Reviews Scored</div><div class="kpi-val" id="k-rev">-</div></div>
    <div class="card"><div class="kpi-label">Qualified Hubs (20+ Reviews)</div><div class="kpi-val" id="k-hubs">-</div></div>
    <div class="card"><div class="kpi-label">Validation (Reliability vs Queue)</div><div class="kpi-val" id="k-corr">-</div></div>
    <div class="card"><div class="kpi-label">#1 Recommendation Driver</div><div class="kpi-val" id="k-drv">-</div></div>
  </div>

  <div class="grid2">
    <div class="card">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;flex-wrap:wrap;gap:8px;">
        <strong>SERVQUAL 5-Dimension Radar Comparison</strong>
        <div>
          <select id="selA"></select>
          <select id="selB"></select>
        </div>
      </div>
      <svg id="radar" viewBox="0 0 380 280" style="width:100%;max-height:280px;"></svg>
    </div>

    <div class="card">
      <strong>Recommendation Drivers (Standardized Logistic Coef on <code>recommended=1</code>)</strong>
      <div style="color:var(--muted);font-size:12px;margin:4px 0 12px;">Recovers 99.8%-missing staff/assurance signals directly from review text.</div>
      <div id="drivers"></div>
    </div>
  </div>

  <div class="card">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;flex-wrap:wrap;gap:8px;">
      <strong>Global Airport SERVQUAL Leaderboard (221 Hubs)</strong>
      <input id="search" type="text" placeholder="Search airport (e.g. singapore, heathrow, lax)..." style="width:280px;" />
    </div>
    <div style="max-height:420px;overflow:auto;">
      <table>
        <thead>
          <tr><th>Rank</th><th>Airport</th><th>Reviews</th><th>Composite</th><th>Gap</th><th>Tangibles</th><th>Reliability</th><th>Responsiveness</th><th>Assurance</th><th>Empathy</th><th>Rec %</th></tr>
        </thead>
        <tbody id="tbody"></tbody>
      </table>
    </div>
  </div>
</div>

<script>
const SUMMARY = {data_json};
document.getElementById("k-rev").textContent = SUMMARY.total_reviews.toLocaleString();
document.getElementById("k-hubs").textContent = SUMMARY.qualified_airports_20plus;
document.getElementById("k-corr").textContent = "r = " + SUMMARY.validation_correlations.reliability_vs_queuing_rating_pearson;
document.getElementById("k-drv").textContent = SUMMARY.recommendation_drivers[0].dimension.toUpperCase();

const drvEl = document.getElementById("drivers");
const maxCoef = Math.max(...SUMMARY.recommendation_drivers.map(d => Math.abs(d.std_coef)));
SUMMARY.recommendation_drivers.forEach(d => {{
  const pct = Math.round((Math.abs(d.std_coef) / maxCoef) * 100);
  drvEl.innerHTML += `<div class="bar-row"><span style="width:120px;text-transform:capitalize;">${{d.dimension}}</span><div class="bar-track"><div class="bar-fill" style="width:${{pct}}%"></div></div><span style="width:55px;text-align:right;">+${{d.std_coef}}</span></div>`;
}});

const selA = document.getElementById("selA");
const selB = document.getElementById("selB");
const sortedNames = [...SUMMARY.airports].sort((a,b) => a.airport_name.localeCompare(b.airport_name));
sortedNames.forEach(a => {{
  selA.add(new Option(a.airport_name, a.airport_name));
  selB.add(new Option(a.airport_name, a.airport_name));
}});
selA.value = SUMMARY.airports.find(a => a.airport_name.includes("singapore-changi"))?.airport_name || sortedNames[0].airport_name;
selB.value = SUMMARY.airports.find(a => a.airport_name.includes("london-heathrow"))?.airport_name || sortedNames[1].airport_name;

function drawRadar() {{
  const a = SUMMARY.airports.find(x => x.airport_name === selA.value);
  const b = SUMMARY.airports.find(x => x.airport_name === selB.value);
  const dims = ["tangibles", "reliability", "responsiveness", "assurance", "empathy"];
  const labels = ["Tangibles", "Reliability", "Responsiveness", "Assurance", "Empathy"];
  const cx = 190, cy = 145, R = 95;
  let svg = "";
  [1, 2, 3, 4, 5].forEach(lvl => {{
    const r = (lvl / 5) * R;
    const pts = dims.map((_, i) => {{
      const ang = -Math.PI / 2 + (2 * Math.PI * i) / 5;
      return `${{cx + r * Math.cos(ang)}},${{cy + r * Math.sin(ang)}}`;
    }}).join(" ");
    svg += `<polygon points="${{pts}}" fill="none" stroke="#334155" stroke-width="1"/>`;
  }});
  dims.forEach((_, i) => {{
    const ang = -Math.PI / 2 + (2 * Math.PI * i) / 5;
    const x2 = cx + R * Math.cos(ang), y2 = cy + R * Math.sin(ang);
    svg += `<line x1="${{cx}}" y1="${{cy}}" x2="${{x2}}" y2="${{y2}}" stroke="#334155"/>`;
    const lx = cx + (R + 22) * Math.cos(ang), ly = cy + (R + 16) * Math.sin(ang);
    svg += `<text x="${{lx}}" y="${{ly}}" fill="#94a3b8" font-size="11" text-anchor="middle">${{labels[i]}}</text>`;
  }});
  function poly(obj, color) {{
    const pts = dims.map((d, i) => {{
      const val = Math.max(1, Math.min(5, obj[d] || 3));
      const r = (val / 5) * R;
      const ang = -Math.PI / 2 + (2 * Math.PI * i) / 5;
      return `${{cx + r * Math.cos(ang)}},${{cy + r * Math.sin(ang)}}`;
    }}).join(" ");
    return `<polygon points="${{pts}}" fill="${{color}}" fill-opacity="0.22" stroke="${{color}}" stroke-width="2"/>`;
  }}
  svg += poly(a, "#38bdf8") + poly(b, "#f472b6");
  svg += `<text x="16" y="20" fill="#38bdf8" font-size="11">■ ${{a.airport_name}} (${{a.servqual_composite}})</text>`;
  svg += `<text x="16" y="36" fill="#f472b6" font-size="11">■ ${{b.airport_name}} (${{b.servqual_composite}})</text>`;
  document.getElementById("radar").innerHTML = svg;
}}
selA.onchange = drawRadar;
selB.onchange = drawRadar;
drawRadar();

function renderTable(q = "") {{
  const tb = document.getElementById("tbody");
  tb.innerHTML = "";
  SUMMARY.airports
    .filter(a => a.airport_name.toLowerCase().includes(q.toLowerCase()))
    .forEach(a => {{
      const gapCls = a.gap_vs_global >= 0 ? "pill-good" : "pill-bad";
      const gapStr = (a.gap_vs_global >= 0 ? "+" : "") + a.gap_vs_global;
      tb.innerHTML += `<tr><td>${{a.servqual_rank}}</td><td>${{a.airport_name}}</td><td>${{a.review_count}}</td><td><b>${{a.servqual_composite}}</b></td><td class="${{gapCls}}">${{gapStr}}</td><td>${{a.tangibles}}</td><td>${{a.reliability}}</td><td>${{a.responsiveness}}</td><td>${{a.assurance}}</td><td>${{a.empathy}}</td><td>${{Math.round(a.recommend_rate*100)}}%</td></tr>`;
    }});
}}
document.getElementById("search").oninput = e => renderTable(e.target.value);
renderTable();
</script>
</body>
</html>"""


def main():
    summary = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
    OUT_HTML.write_text(build_html(summary), encoding="utf-8")
    print("Built BI Dashboard ->", OUT_HTML)


if __name__ == "__main__":
    main()
