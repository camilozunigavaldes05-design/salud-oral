"""Convierte la dirección de una consulta en coordenadas, una sola vez.

Usa Nominatim, el geocodificador de OpenStreetMap: no pide clave ni
facturación. Su política exige identificar la aplicación en el
`User-Agent` y no hacer consultas masivas; acá se llama una vez por
profesional, cuando edita su dirección, así que estamos muy dentro.

**Nunca interrumpe el guardado.** Si Nominatim no responde, tarda de más o
no reconoce la dirección, la consulta se guarda igual y queda sin
coordenadas: el profesional ve un aviso y el mapa no aparece. Perder el
mapa es molesto; perder lo que el profesional acaba de escribir, no.
"""

import json
import logging
import urllib.error
import urllib.parse
import urllib.request

logger = logging.getLogger(__name__)

SERVICIO = "https://nominatim.openstreetmap.org/search"

# La política de Nominatim pide un identificador real con forma de contacto.
AGENTE = "SaludOral/1.0 (proyecto academico; contacto: saludoralproyecto@gmail.com)"

# Corto a propósito: esto corre dentro de la petición del profesional que
# aprieta "Guardar". Más de tres segundos y la pantalla se siente colgada.
ESPERA_SEGUNDOS = 3

PAIS = "cl"


def coordenadas(direccion):
    """(latitud, longitud) de la dirección, o None si no se pudo ubicar.

    `direccion` es la línea completa: calle, centro y comuna.
    """
    consulta = (direccion or "").strip()
    if not consulta:
        return None

    parametros = urllib.parse.urlencode({
        "q": consulta,
        "format": "jsonv2",
        "limit": 1,
        "countrycodes": PAIS,
    })
    peticion = urllib.request.Request(
        f"{SERVICIO}?{parametros}",
        headers={"User-Agent": AGENTE, "Accept-Language": "es"},
    )

    try:
        with urllib.request.urlopen(peticion, timeout=ESPERA_SEGUNDOS) as respuesta:
            datos = json.loads(respuesta.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ValueError, OSError) as error:
        # Que el servicio esté caído no es culpa del profesional ni motivo
        # para perderle lo que escribió.
        logger.warning("No se pudo geocodificar %r: %s", consulta, error)
        return None

    if not datos:
        return None

    try:
        return float(datos[0]["lat"]), float(datos[0]["lon"])
    except (KeyError, IndexError, TypeError, ValueError):
        logger.warning("Nominatim respondió algo inesperado para %r", consulta)
        return None
