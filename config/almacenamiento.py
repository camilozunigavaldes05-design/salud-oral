"""Dónde viven las imágenes: disco local o Supabase Storage.

En desarrollo el disco local basta y no exige configurar nada. Publicado
no sirve: el disco del servidor es efímero y **cada despliegue borraría
todas las fotos**, las de perfil y las clínicas.

El backend se elige solo. Si hay credenciales de Supabase, se usan; si
no, el disco. Así nadie del equipo tiene que configurar nada para
trabajar en local, y el servidor publicado no puede quedarse por error
escribiendo en un disco que se borra.

El bucket es privado y la clave es la de servicio: nadie llega a una
imagen por URL. Quién puede ver qué lo siguen decidiendo las vistas de
Django, igual que antes.
"""

import json
import logging
import urllib.error
import urllib.parse
import urllib.request

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import FileSystemStorage

logger = logging.getLogger(__name__)

ESPERA_SEGUNDOS = 20


class ErrorDeAlmacenamiento(Exception):
    """No se pudo guardar, leer o borrar. El llamador decide qué decir."""


def _hay_supabase():
    return bool(
        getattr(settings, "SUPABASE_URL", "")
        and getattr(settings, "SUPABASE_SERVICE_KEY", "")
    )


def _disco():
    return FileSystemStorage(location=settings.ALMACENAMIENTO_PRIVADO)


def _url(ruta):
    base = settings.SUPABASE_URL.rstrip("/")
    bucket = urllib.parse.quote(settings.SUPABASE_BUCKET)
    # quote con safe="/" para que las barras de la ruta sigan siendo
    # carpetas y no %2F, que Supabase trataria como un nombre raro.
    return f"{base}/storage/v1/object/{bucket}/{urllib.parse.quote(ruta, safe='/')}"


def _pedir(metodo, ruta, cuerpo=None, tipo=None):
    peticion = urllib.request.Request(_url(ruta), method=metodo, data=cuerpo)
    peticion.add_header("Authorization", f"Bearer {settings.SUPABASE_SERVICE_KEY}")
    if tipo:
        peticion.add_header("Content-Type", tipo)
        # Sin esto, subir dos veces la misma ruta da 409 en vez de reemplazar.
        peticion.add_header("x-upsert", "true")
    try:
        with urllib.request.urlopen(peticion, timeout=ESPERA_SEGUNDOS) as respuesta:
            return respuesta.read()
    except urllib.error.HTTPError as error:
        detalle = error.read()[:300].decode("utf-8", "replace")
        raise ErrorDeAlmacenamiento(
            f"Supabase respondió {error.code} al {metodo} {ruta}: {detalle}"
        ) from error
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise ErrorDeAlmacenamiento(
            f"No se pudo contactar a Supabase Storage: {error}"
        ) from error


def guardar(ruta, contenido, tipo="application/octet-stream"):
    """Guarda los bytes en `ruta` y devuelve la ruta con la que leerlos."""
    if not _hay_supabase():
        return _disco().save(ruta, ContentFile(contenido))
    _pedir("POST", ruta, cuerpo=contenido, tipo=tipo)
    return ruta


def leer(ruta):
    """Devuelve los bytes, o levanta FileNotFoundError si no está."""
    if not _hay_supabase():
        with _disco().open(ruta, "rb") as archivo:
            return archivo.read()
    try:
        return _pedir("GET", ruta)
    except ErrorDeAlmacenamiento as error:
        # Las vistas ya saben traducir un archivo ausente a un 404; que
        # Supabase conteste 400 o 404 es un detalle suyo, no de ellas.
        if " 404 " in str(error) or " 400 " in str(error):
            raise FileNotFoundError(ruta) from error
        raise


def eliminar(ruta):
    """Borra el archivo. Que ya no esté también cumple el objetivo."""
    if not ruta:
        return
    if not _hay_supabase():
        try:
            _disco().delete(ruta)
        except (FileNotFoundError, OSError):
            pass
        return
    try:
        _pedir("DELETE", ruta)
    except ErrorDeAlmacenamiento as error:
        # Que ya no este no es un fallo: el objetivo era que no estuviera.
        # El backend de disco se comporta igual, y asi borrar dos veces no
        # llena el registro de advertencias que nadie tiene que atender.
        if "NoSuchKey" in str(error) or "not_found" in str(error):
            return
        logger.warning("No se pudo borrar %r de Supabase: %s", ruta, error)


def donde_guarda():
    """Para que el arranque pueda decir en voz alta dónde está escribiendo."""
    return "Supabase Storage" if _hay_supabase() else "disco local"
