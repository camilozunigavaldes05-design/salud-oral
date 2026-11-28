/* Comodidades para publicar horas. Nada de esto es necesario.
 *
 * Sin JavaScript la pantalla funciona igual: el calendario son enlaces, las
 * franjas son casillas y el largo de la franja se cambia con su botón. Esto
 * solo ahorra clics y dice cuántas horas van marcadas.
 *
 * El auto-envío del selector de duración vive en auto-enviar.js, que el
 * directorio de profesionales también usa.
 */
(function () {
  "use strict";

  var form = document.getElementById("form-horas");
  if (!form) return;

  var casillas = Array.prototype.slice.call(
    form.querySelectorAll('input[name="franjas"]')
  );
  if (!casillas.length) return;

  form.querySelectorAll("[data-solo-con-js]").forEach(function (boton) {
    boton.hidden = false;
  });

  var rotulo = form.querySelector("[data-rotulo-publicar]");
  var textoBase = rotulo ? rotulo.textContent : "";

  function contar() {
    return casillas.filter(function (c) { return c.checked; }).length;
  }

  // El botón dice cuántas horas se van a publicar antes de apretarlo.
  function refrescar() {
    if (!rotulo) return;
    var n = contar();
    if (n === 0) rotulo.textContent = textoBase;
    else if (n === 1) rotulo.textContent = "Publicar 1 hora";
    else rotulo.textContent = "Publicar " + n + " horas";
  }

  // Shift+clic marca todo lo que hay entre la última casilla usada y esta:
  // abrir una tarde entera son dos clics en vez de doce.
  var ultima = null;
  casillas.forEach(function (casilla, indice) {
    casilla.addEventListener("click", function (evento) {
      if (evento.shiftKey && ultima !== null) {
        var desde = Math.min(ultima, indice);
        var hasta = Math.max(ultima, indice);
        for (var i = desde; i <= hasta; i++) casillas[i].checked = casilla.checked;
      }
      ultima = indice;
      refrescar();
    });
    casilla.addEventListener("change", refrescar);
  });

  form.addEventListener("reset", function () {
    // El reset del navegador corre después de este evento.
    window.setTimeout(function () {
      ultima = null;
      refrescar();
    }, 0);
  });

  refrescar();
})();
