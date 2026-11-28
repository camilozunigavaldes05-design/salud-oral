import os
import sys
import threading

from django.apps import AppConfig


class EvaluacionesConfig(AppConfig):
    name = 'evaluaciones'

    def ready(self):
        """Carga el modelo al arrancar, no en la primera evaluación.

        Importar torch y leer el checkpoint toma varios segundos. Si eso
        ocurre durante la primera evaluación, compite con el límite de 10
        segundos de `probabilidad_de_riesgo` y el paciente ve "el análisis
        superó el tiempo máximo". Pasa sobre todo en un plan gratuito que
        duerme el servicio y lo despierta con el disco frío.

        En local se activa solo con `runserver`. Publicado, bajo Gunicorn,
        `runserver` no aparece en sys.argv, así que lo decide la variable
        PRECARGAR_MODELO. No se enciende siempre porque en las pruebas y
        en los comandos de gestión cargar 346 MB de modelo es puro gasto.
        """
        if "test" in sys.argv:
            return

        es_servidor = "runserver" in sys.argv
        es_proceso_principal = os.environ.get("RUN_MAIN") == "true" or "--noreload" in sys.argv
        por_entorno = os.environ.get("PRECARGAR_MODELO", "").strip().lower() in (
            "1", "true", "si", "yes",
        )

        if (es_servidor and es_proceso_principal) or por_entorno:
            from .clasificador import precargar_modelo

            threading.Thread(target=precargar_modelo, daemon=True).start()
