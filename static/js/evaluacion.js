/* Estado de espera mientras corre el modelo: son hasta 10 segundos.
   Sin este archivo el formulario funciona igual: solo se pierde el aviso. */
(function () {
  "use strict";

  var formulario = document.querySelector("[data-formulario-evaluacion]");
  if (!formulario) return;

  var boton = document.getElementById("boton-enviar");
  var analizando = document.getElementById("analizando");

  // La miniatura la pone camara.js, que es comun a los tres formularios
  // con foto. Aca solo queda el aviso de que el modelo esta trabajando.

  formulario.addEventListener("submit", function () {
    if (boton) {
      boton.disabled = true;
      boton.textContent = "Analizando la fotografía…";
    }
    if (analizando) {
      // El formulario se va y queda el aviso: el paciente ve que algo ocurre.
      formulario.hidden = true;
      analizando.hidden = false;
    }
  });
})();
