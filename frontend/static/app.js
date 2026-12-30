async function loadAll() {
  const res = await fetch("/api/summary");
  const d = await res.json();
  const b = d.benchmark || {};
  const strats = b.strategies || {};
  const lw = strats.ledoit_wolf_min_var;
  const ew = strats.equal_weight;

  if (lw && ew) {
    document.getElementById("kpiLwSharpe").textContent = lw.heldout.sharpe_net;
    document.getElementById("kpiEwSharpe").textContent = ew.heldout.sharpe_net;
    document.getElementById("kpiLwMdd").textContent = `${lw.heldout.max_drawdown_pct}%`;
    document.getElementById("kpiVar").textContent = `${(lw.var_95_check.heldout_exceedance_rate * 100).toFixed(2)}%`;
    document.getElementById("kpiBeta").textContent = b.ff5_attribution_heldout.ledoit_wolf_min_var.betas["Mkt-RF"];
    document.getElementById("kpiTurn").textContent = `${lw.annualized_turnover_pct}%`;

    document.getElementById("stratBody").innerHTML = Object.entries(strats).map(([name, m]) => {
      const cr = b.crisis_stress_observed[name] || {};
      return `<tr>
        <td><strong>${name}</strong></td>
        <td>${m.heldout.ann_return_pct}%</td>
        <td>${m.heldout.ann_vol_pct}%</td>
        <td>${m.heldout.sharpe_net}</td>
        <td>${m.heldout.max_drawdown_pct}%</td>
        <td>${cr.gfc_2008_cum_return_pct ?? "—"}%</td>
        <td>${cr.covid_2020_cum_return_pct ?? "—"}%</td>
      </tr>`;
    }).join("");

    const lwBetas = b.ff5_attribution_heldout.ledoit_wolf_min_var.betas;
    const ewBetas = b.ff5_attribution_heldout.equal_weight.betas;
    const facs = Object.keys(lwBetas);
    Plotly.newPlot("betaChart", [
      { x: facs, y: facs.map((f) => ewBetas[f]), name: "Equal Weight", type: "bar", marker: { color: "#64748b" } },
      { x: facs, y: facs.map((f) => lwBetas[f]), name: "Ledoit-Wolf MinVar", type: "bar", marker: { color: "#0f766e" } },
    ], { margin: { t: 10, r: 10, b: 36, l: 42 }, barmode: "group" }, { responsive: true });
  }

  const ws = d.wealth_series || [];
  if (ws.length) {
    const x = ws.map((r) => r.date);
    Plotly.newPlot("wealthChart", [
      { x, y: ws.map((r) => r.equal_weight_wealth), name: "Equal Weight", mode: "lines", line: { color: "#64748b" } },
      { x, y: ws.map((r) => r.sample_min_var_wealth), name: "Sample MinVar", mode: "lines", line: { color: "#94a3b8", dash: "dot" } },
      { x, y: ws.map((r) => r.ledoit_wolf_min_var_wealth), name: "Ledoit-Wolf MinVar", mode: "lines", line: { color: "#0f766e", width: 3 } },
    ], { margin: { t: 10, r: 10, b: 36, l: 44 } }, { responsive: true });
  }
}

document.getElementById("exportWeightsBtn").addEventListener("click", () => {
  window.location.href = "/api/export/weights-csv";
});

document.getElementById("stressForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const res = await fetch("/api/stress", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      strategy: document.getElementById("stressStrat").value,
      mkt_shock_pct: Number(document.getElementById("mktShock").value),
      hml_shock_pct: Number(document.getElementById("hmlShock").value),
      smb_shock_pct: -2.0,
    }),
  });
  const s = await res.json();
  document.getElementById("stressOut").innerHTML = `
    <strong>${s.label}</strong> · Strategy=${s.strategy} (Mkt Beta=${s.mkt_beta}) → Estimated Shock Impact: <strong>${s.estimated_portfolio_impact_pct}%</strong>
  `;
});

loadAll();
