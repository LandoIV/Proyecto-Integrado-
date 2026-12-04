// SGR · gráficos del dashboard (Chart.js 4). Los datos llegan con json_script desde la vista.
(function () {
  if (!window.Chart) return;
  var STATUS = { verde: '#0aac23', ambar: '#fbb315', rojo: '#dc3c3d' };
  var TEXTO = { verde: 'En meta', ambar: 'En riesgo', rojo: 'Bajo lo esperado' };
  var fmt = function (n) { return Number(n).toLocaleString('es-CL', { maximumFractionDigits: 1 }); };
  Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;
  Chart.defaults.font.size = 12;
  Chart.defaults.color = '#5c636a';

  // Líneas de referencia (esperado al día y mínimo exigido) sobre el eje de valores.
  var lineasRef = {
    id: 'lineasRef',
    afterDatasetsDraw: function (chart, args, opts) {
      var area = chart.chartArea, eje = chart.options.indexAxis === 'y' ? chart.scales.x : chart.scales.y, ctx = chart.ctx;
      (opts.lineas || []).forEach(function (l) {
        var p = eje.getPixelForValue(l.valor);
        ctx.save(); ctx.strokeStyle = l.color; ctx.lineWidth = 2; ctx.setLineDash(l.trazo || [6, 4]); ctx.beginPath();
        if (chart.options.indexAxis === 'y') { ctx.moveTo(p, area.top); ctx.lineTo(p, area.bottom); }
        else { ctx.moveTo(area.left, p); ctx.lineTo(area.right, p); }
        ctx.stroke(); ctx.restore();
      });
    }
  };

  var nodo = document.getElementById('datos-grafico');
  if (!nodo) return;
  var g = JSON.parse(nodo.textContent);

  // Cumplimiento total por funcionario (barras horizontales ordenadas, color = semáforo).
  var lienzo = document.getElementById('grafico-funcionarios');
  if (lienzo && g.nombres && g.nombres.length) {
    lienzo.parentElement.style.height = (g.nombres.length * 30 + 50) + 'px';
    new Chart(lienzo, {
      type: 'bar',
      data: { labels: g.nombres, datasets: [{ label: 'Cumplimiento total', data: g.totales,
        backgroundColor: g.colores.map(function (c) { return STATUS[c]; }), borderRadius: 4, borderSkipped: 'start',
        barThickness: 16, borderColor: '#fff', borderWidth: { top: 1, bottom: 1 } }] },
      options: {
        indexAxis: 'y', maintainAspectRatio: false, animation: false,
        scales: {
          x: { min: 0, suggestedMax: 120, grid: { color: '#f0f0f0' }, border: { display: false }, ticks: { callback: function (v) { return v + ' %'; } } },
          y: { grid: { display: false }, border: { color: '#ccc' } }
        },
        plugins: {
          legend: { display: false },
          tooltip: { callbacks: { label: function (c) { return ' ' + fmt(c.parsed.x) + ' % · ' + TEXTO[g.colores[c.dataIndex]]; } } },
          lineasRef: { lineas: [{ valor: g.esperado, color: '#1f2328' }, { valor: g.minimo, color: '#8c0e15', trazo: [2, 3] }] }
        }
      },
      plugins: [lineasRef]
    });
  }

  // Tendencia: actividades aprobadas por semana (una serie: sin leyenda, el título la nombra).
  var tendencia = document.getElementById('grafico-tendencia');
  if (tendencia && g.semanas && g.semanas.length) {
    new Chart(tendencia, {
      type: 'line',
      data: { labels: g.semanas, datasets: [{ label: 'Actividades aprobadas', data: g.semanas_n, borderColor: '#257de0',
        backgroundColor: '#257de0', borderWidth: 2, pointRadius: 4, pointHoverRadius: 6, pointBorderColor: '#fff', pointBorderWidth: 2, tension: 0 }] },
      options: {
        maintainAspectRatio: false, animation: false, interaction: { mode: 'index', intersect: false },
        scales: { y: { beginAtZero: true, grid: { color: '#f0f0f0' }, border: { display: false }, ticks: { precision: 0 } },
                  x: { grid: { display: false }, title: { display: true, text: 'Semana que comienza el' } } },
        plugins: { legend: { display: false },
          tooltip: { callbacks: { title: function (i) { return 'Semana del ' + i[0].label; }, label: function (c) { return ' ' + c.parsed.y + ' actividades aprobadas'; } } } }
      }
    });
  }
})();
