/**
 * Zero-dependency SVG Data Science visualization library.
 */
const Charts = (() => {
  const esc = API.escapeHtml;

  function renderBarChart(container, items, { maxValue = 100, suffix = "%", height = 230 } = {}) {
    if (!container) return;
    if (!items || !items.length) {
      container.innerHTML = `<p class="page-subtitle">No chart data available.</p>`;
      return;
    }
    const width = Math.max(420, items.length * 76);
    const padL = 42, padR = 16, padT = 22, padB = 46;
    const plotW = width - padL - padR;
    const plotH = height - padT - padB;
    const barW = Math.min(44, (plotW / items.length) * 0.58);
    const step = plotW / items.length;

    let bars = "";
    items.forEach((it, idx) => {
      const val = Math.max(0, Number(it.value) || 0);
      const barH = (Math.min(val, maxValue) / maxValue) * plotH;
      const x = padL + idx * step + (step - barW) / 2;
      const y = padT + (plotH - barH);
      const color = it.color || "#4f46e5";
      bars += `
        <rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${barW.toFixed(1)}" height="${barH.toFixed(1)}" rx="6" fill="${color}">
          <title>${esc(it.label)}: ${val}${esc(suffix)}</title>
        </rect>
        <text x="${(x + barW / 2).toFixed(1)}" y="${(y - 6).toFixed(1)}" text-anchor="middle" font-size="11" font-weight="700" fill="#0f172a">${val}${esc(suffix)}</text>
        <text x="${(x + barW / 2).toFixed(1)}" y="${height - 14}" text-anchor="middle" font-size="11" fill="#475569">${esc(it.shortLabel || it.label)}</text>
      `;
    });

    const gridLines = [0, 0.25, 0.5, 0.75, 1].map((t) => {
      const gy = padT + plotH * (1 - t);
      const gv = Math.round(maxValue * t);
      return `
        <line x1="${padL}" y1="${gy.toFixed(1)}" x2="${width - padR}" y2="${gy.toFixed(1)}" stroke="#e2e8f0" stroke-dasharray="3,3" />
        <text x="${padL - 6}" y="${(gy + 4).toFixed(1)}" text-anchor="end" font-size="10" fill="#94a3b8">${gv}</text>
      `;
    }).join("");

    container.innerHTML = `
      <svg viewBox="0 0 ${width} ${height}" style="width:100%;max-width:${width}px;height:auto;">
        ${gridLines}
        <line x1="${padL}" y1="${padT + plotH}" x2="${width - padR}" y2="${padT + plotH}" stroke="#cbd5e1" />
        ${bars}
      </svg>
    `;
  }

  function renderLineChart(container, points, { maxValue = 10, minValue = 0, height = 220, color = "#4f46e5" } = {}) {
    if (!container) return;
    if (!points || !points.length) {
      container.innerHTML = `<p class="page-subtitle">No trend data available.</p>`;
      return;
    }
    const width = 480;
    const padL = 40, padR = 24, padT = 22, padB = 36;
    const plotW = width - padL - padR;
    const plotH = height - padT - padB;
    const span = Math.max(1e-6, maxValue - minValue);

    const coords = points.map((pt, i) => {
      const x = points.length === 1 ? padL + plotW / 2 : padL + (i / (points.length - 1)) * plotW;
      const y = padT + plotH * (1 - (Math.max(minValue, Math.min(maxValue, pt.value)) - minValue) / span);
      return { x, y, ...pt };
    });

    const polyPts = coords.map((c) => `${c.x.toFixed(1)},${c.y.toFixed(1)}`).join(" ");
    const areaPts = `${coords[0].x.toFixed(1)},${padT + plotH} ${polyPts} ${coords[coords.length - 1].x.toFixed(1)},${padT + plotH}`;

    const dots = coords.map((c) => `
      <circle cx="${c.x.toFixed(1)}" cy="${c.y.toFixed(1)}" r="5" fill="${color}" stroke="#fff" stroke-width="2">
        <title>${esc(c.label)}: ${c.value}</title>
      </circle>
      <text x="${c.x.toFixed(1)}" y="${(c.y - 10).toFixed(1)}" text-anchor="middle" font-size="11" font-weight="700" fill="#0f172a">${c.value}</text>
      <text x="${c.x.toFixed(1)}" y="${height - 10}" text-anchor="middle" font-size="11" fill="#475569">${esc(c.label)}</text>
    `).join("");

    container.innerHTML = `
      <svg viewBox="0 0 ${width} ${height}" style="width:100%;height:auto;">
        <line x1="${padL}" y1="${padT + plotH}" x2="${width - padR}" y2="${padT + plotH}" stroke="#cbd5e1" />
        <polygon points="${areaPts}" fill="${color}" fill-opacity="0.12" />
        <polyline points="${polyPts}" fill="none" stroke="${color}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" />
        ${dots}
      </svg>
    `;
  }

  function renderScatterClusters(container, students, { height = 270 } = {}) {
    if (!container) return;
    if (!students || !students.length) {
      container.innerHTML = `<p class="page-subtitle">No student scatter points available.</p>`;
      return;
    }
    const width = 520;
    const padL = 46, padR = 20, padT = 20, padB = 42;
    const plotW = width - padL - padR;
    const plotH = height - padT - padB;
    const palette = ["#10b981", "#4f46e5", "#f59e0b", "#ef4444"];

    const xMin = 40, xMax = 100, yMin = 30, yMax = 100;
    const mapX = (v) => padL + ((Math.max(xMin, Math.min(xMax, v)) - xMin) / (xMax - xMin)) * plotW;
    const mapY = (v) => padT + plotH * (1 - (Math.max(yMin, Math.min(yMax, v)) - yMin) / (yMax - yMin));

    // 75% attendance reference line
    const ref75 = mapX(75);
    const grid = [40, 60, 80, 100].map((v) => {
      const gx = mapX(v);
      return `<line x1="${gx.toFixed(1)}" y1="${padT}" x2="${gx.toFixed(1)}" y2="${padT + plotH}" stroke="#f1f5f9" />
              <text x="${gx.toFixed(1)}" y="${height - 16}" text-anchor="middle" font-size="10" fill="#64748b">${v}%</text>`;
    }).join("") + [40, 60, 80, 100].map((v) => {
      const gy = mapY(v);
      return `<line x1="${padL}" y1="${gy.toFixed(1)}" x2="${width - padR}" y2="${gy.toFixed(1)}" stroke="#f1f5f9" />
              <text x="${padL - 8}" y="${(gy + 4).toFixed(1)}" text-anchor="end" font-size="10" fill="#64748b">${v}</text>`;
    }).join("");

    const dots = students.map((s) => {
      const cx = mapX(s.attendance_pct);
      const cy = mapY(s.overall_score);
      const col = palette[(s.cluster_id || 0) % palette.length];
      return `<circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="6" fill="${col}" fill-opacity="0.86" stroke="#fff" stroke-width="1.5">
        <title>${esc(s.roll_number)} (${esc(s.full_name)})&#10;Cluster: ${esc(s.cluster_label)}&#10;Attendance: ${s.attendance_pct}% | Score: ${s.overall_score}</title>
      </circle>`;
    }).join("");

    container.innerHTML = `
      <svg viewBox="0 0 ${width} ${height}" style="width:100%;height:auto;">
        ${grid}
        <line x1="${ref75.toFixed(1)}" y1="${padT}" x2="${ref75.toFixed(1)}" y2="${padT + plotH}" stroke="#ef4444" stroke-dasharray="4,4" />
        <text x="${(ref75 + 4).toFixed(1)}" y="${padT + 12}" font-size="10" fill="#ef4444" font-weight="600">75% Min</text>
        <line x1="${padL}" y1="${padT + plotH}" x2="${width - padR}" y2="${padT + plotH}" stroke="#cbd5e1" />
        <line x1="${padL}" y1="${padT}" x2="${padL}" y2="${padT + plotH}" stroke="#cbd5e1" />
        <text x="${padL + plotW / 2}" y="${height - 2}" text-anchor="middle" font-size="11" font-weight="600" fill="#475569">Attendance %</text>
        <text x="14" y="${padT + plotH / 2}" text-anchor="middle" font-size="11" font-weight="600" fill="#475569" transform="rotate(-90 14 ${padT + plotH / 2})">Overall Score</text>
        ${dots}
      </svg>
      <div style="display:flex;flex-wrap:wrap;gap:0.75rem;margin-top:0.5rem;font-size:0.78rem;">
        <span><strong style="color:#10b981;">&#9679;</strong> High Achievers</span>
        <span><strong style="color:#4f46e5;">&#9679;</strong> Consistent Performers</span>
        <span><strong style="color:#f59e0b;">&#9679;</strong> Developing / Practical</span>
        <span><strong style="color:#ef4444;">&#9679;</strong> At-Risk / Support</span>
      </div>
    `;
  }

  function renderCorrelationHeatmap(container, labels, matrix) {
    if (!container) return;
    if (!labels || !labels.length) {
      container.innerHTML = `<p class="page-subtitle">No correlation matrix available.</p>`;
      return;
    }
    let html = `<div class="table-wrap"><table><thead><tr><th>Feature</th>`;
    labels.forEach((l) => { html += `<th>${esc(l)}</th>`; });
    html += `</tr></thead><tbody>`;
    matrix.forEach((row, rIdx) => {
      html += `<tr><td><strong>${esc(labels[rIdx])}</strong></td>`;
      row.forEach((val) => {
        const intensity = Math.min(1, Math.abs(val));
        const bg = val >= 0
          ? `rgba(79, 70, 229, ${(0.08 + intensity * 0.65).toFixed(2)})`
          : `rgba(239, 68, 68, ${(0.08 + intensity * 0.65).toFixed(2)})`;
        const fg = intensity > 0.55 ? "#ffffff" : "#0f172a";
        html += `<td style="background:${bg};color:${fg};font-weight:700;text-align:center;">${val.toFixed(2)}</td>`;
      });
      html += `</tr>`;
    });
    html += `</tbody></table></div>`;
    container.innerHTML = html;
  }

  return {
    renderBarChart,
    renderLineChart,
    renderScatterClusters,
    renderCorrelationHeatmap,
  };
})();
