// SGR · utilidades de interfaz (sin dependencias)
(function () {
  // Búsqueda dinámica: al escribir, recarga solo el listado con los filtros actuales.
  document.querySelectorAll('[data-busqueda-dinamica]').forEach(function (form) {
    var destino = document.querySelector(form.dataset.busquedaDinamica);
    var temporizador;
    function buscar() {
      var params = new URLSearchParams(new FormData(form));
      fetch(form.action + '?' + params.toString(), { headers: { 'X-Requested-With': 'fetch' } })
        .then(function (r) { return r.text(); })
        .then(function (html) { destino.innerHTML = html; history.replaceState(null, '', '?' + params.toString()); });
    }
    form.querySelectorAll('input, select').forEach(function (campo) {
      campo.addEventListener(campo.tagName === 'SELECT' || campo.type === 'date' ? 'change' : 'input', function () {
        clearTimeout(temporizador); temporizador = setTimeout(buscar, 250);
      });
    });
  });

  // Muestra/oculta la fecha comprometida según el check "ingresar al Tubo".
  var tubo = document.getElementById('id_ingresa_tubo');
  if (tubo) {
    var bloque = document.getElementById('id_fecha_compromiso').closest('.mb-3');
    var sincronizar = function () { bloque.style.display = tubo.checked ? '' : 'none'; };
    tubo.addEventListener('change', sincronizar); sincronizar();
  }

  // Suma de ponderaciones en vivo en la asignación de metas.
  var tabla = document.getElementById('tabla-asignacion');
  if (tabla) {
    var total = document.getElementById('suma-ponderacion');
    var recalcular = function () {
      var suma = 0;
      tabla.querySelectorAll('tbody tr').forEach(function (tr) {
        var check = tr.querySelector('input[type=checkbox]');
        var pond = tr.querySelector('input[name^=pond_]');
        tr.querySelectorAll('input[type=number]').forEach(function (i) { i.disabled = !check.checked; });
        if (check.checked) suma += parseFloat((pond.value || '0').replace(',', '.')) || 0;
      });
      total.textContent = suma.toFixed(2).replace('.', ',') + ' %';
      total.className = 'fw-bold ' + (Math.abs(suma - 100) < 0.001 ? 'text-success' : 'text-danger');
    };
    tabla.addEventListener('input', recalcular); tabla.addEventListener('change', recalcular); recalcular();
  }

  // Envío automático de filtros y confirmaciones (sin JavaScript en línea, compatible con la CSP).
  document.querySelectorAll('select[data-autoenvio]').forEach(function (s) {
    s.addEventListener('change', function () { s.form.submit(); });
  });
  document.querySelectorAll('form[data-confirmar]').forEach(function (f) {
    f.addEventListener('submit', function (e) { if (!window.confirm(f.dataset.confirmar)) e.preventDefault(); });
  });

  // Registro del service worker (app móvil instalable)
  if ('serviceWorker' in navigator) {
    window.addEventListener('load', function () { navigator.serviceWorker.register('/sw.js').catch(function () {}); });
  }
})();
