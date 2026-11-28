/* Miniatura y nombre del archivo elegido. Nada de esto es necesario.
 *
 * Tomar la foto y elegirla funcionan sin JavaScript: son dos <input> con
 * sus <label>, y el navegador los activa solo. Esto agrega lo que se
 * pierde al ocultar los input: saber qué archivo quedó puesto.
 */
(function () {
  "use strict";

  document.querySelectorAll("[data-tomar-foto]").forEach(function (grupo) {
    var entradas = grupo.querySelectorAll('input[type="file"]');
    var rotulo = grupo.querySelector("[data-foto-elegida]");
    var vista = grupo.querySelector("[data-foto-vista]");
    var urlPrevia = null;

    entradas.forEach(function (entrada) {
      entrada.addEventListener("change", function () {
        var archivo = entrada.files && entrada.files[0];

        // Solo un input puede llevar archivo: si no, el navegador manda
        // los dos y el servidor se queda con el ultimo, que no es
        // necesariamente el que la persona acaba de elegir.
        entradas.forEach(function (otra) {
          if (otra !== entrada) otra.value = "";
        });

        if (urlPrevia) {
          URL.revokeObjectURL(urlPrevia);
          urlPrevia = null;
        }

        if (!archivo) {
          if (rotulo) rotulo.textContent = "";
          if (vista) vista.hidden = true;
          return;
        }

        if (rotulo) rotulo.textContent = archivo.name;
        if (vista) {
          urlPrevia = URL.createObjectURL(archivo);
          vista.querySelector("img").src = urlPrevia;
          vista.hidden = false;
        }
      });
    });
  });
})();
