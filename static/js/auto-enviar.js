/* Formularios de filtro que se envían solos al cambiar un control.
 *
 * Sin JavaScript el formulario se envía con su botón, que es lo que
 * marca `data-ocultar-con-js`. Con JavaScript el botón sobra y estorba,
 * así que se esconde.
 *
 * Lo usan el directorio de profesionales y la grilla de horarios.
 */
(function () {
  "use strict";

  document.querySelectorAll("[data-auto-enviar]").forEach(function (form) {
    form.querySelectorAll("[data-ocultar-con-js]").forEach(function (boton) {
      boton.hidden = true;
    });
    form.addEventListener("change", function () {
      form.submit();
    });
  });
})();
