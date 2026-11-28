"""Imagenes de las evaluaciones.

El backend (disco o Supabase) lo decide config.almacenamiento; aca solo
vive como se nombran los archivos de esta app.
"""

import uuid

from config.almacenamiento import eliminar as _eliminar
from config.almacenamiento import guardar as _guardar
from config.almacenamiento import leer as _leer

TIPOS = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png"}


def guardar_imagen(paciente_id, contenido, extension):
    nombre = f"pacientes/{paciente_id}/{uuid.uuid4().hex}.{extension}"
    return _guardar(nombre, contenido, TIPOS.get(extension, "image/jpeg"))


def leer_imagen(nombre):
    return _leer(nombre)


def eliminar_imagen(nombre):
    _eliminar(nombre)
