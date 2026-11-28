"""Foto de perfil del profesional: validación, recorte y guardado.

El retrato no es como la foto de una evaluación. Esa es un dato clínico;
esta es una cara, y existe para que las dos partes sepan con quién tratan.
Quién puede ver cuál lo decide la vista: la del profesional la ve cualquiera
con sesión, porque está en el directorio público; la del paciente solo él
mismo y un profesional con una cita vigente.

Lo que sube el profesional nunca se guarda tal cual. Se reabre con Pillow,
se recorta cuadrado, se reescala y se vuelve a codificar a JPEG. Eso lo
deja liviano y, sobre todo, **borra el EXIF**: una foto tomada con el
teléfono puede traer las coordenadas GPS de dónde se tomó, y eso no tiene
por qué llegar al navegador de cada paciente que mira el directorio.
"""

import io
import uuid

from PIL import Image, ImageOps

from config.almacenamiento import eliminar as _eliminar
from config.almacenamiento import guardar as _guardar
from config.almacenamiento import leer as _leer

TAMANO_MAXIMO = 8 * 1024 * 1024
FORMATOS_PERMITIDOS = ("JPEG", "PNG", "WEBP")

# Se muestra a 96px en la tarjeta y a 128px en la ficha. 400 deja margen
# para pantallas de alta densidad sin guardar una foto de 4000px.
LADO = 400
CALIDAD = 82

MIME = "image/jpeg"


class RetratoInvalido(Exception):
    """Lo que subió no sirve como foto; el mensaje va directo al profesional."""


def procesar(contenido):
    """Devuelve el JPEG cuadrado listo para guardar, o levanta RetratoInvalido."""
    if len(contenido) > TAMANO_MAXIMO:
        raise RetratoInvalido(
            "La imagen pesa más de 8 MB. Elige una foto más liviana."
        )

    try:
        with Image.open(io.BytesIO(contenido)) as prueba:
            formato = prueba.format
            prueba.verify()
    except Exception:
        raise RetratoInvalido(
            "El archivo no es una imagen válida. Usa una foto en JPEG, PNG o WEBP."
        )

    if formato not in FORMATOS_PERMITIDOS:
        raise RetratoInvalido("Formato no permitido. Usa JPEG, PNG o WEBP.")

    # verify() deja el archivo inutilizable, así que se reabre para trabajar.
    with Image.open(io.BytesIO(contenido)) as imagen:
        # exif_transpose respeta la rotación que anotó la cámara; sin esto
        # las fotos verticales de teléfono salen acostadas.
        imagen = ImageOps.exif_transpose(imagen)
        imagen = imagen.convert("RGB")
        # fit recorta al centro en vez de deformar la cara.
        imagen = ImageOps.fit(imagen, (LADO, LADO), method=Image.LANCZOS)

        salida = io.BytesIO()
        # Sin pasar `exif=`, el JPEG nuevo nace sin metadatos.
        imagen.save(salida, format="JPEG", quality=CALIDAD, optimize=True)
        return salida.getvalue()


def guardar(usuario_id, contenido):
    """Guarda el JPEG ya procesado y devuelve su ruta."""
    nombre = f"retratos/{usuario_id}/{uuid.uuid4().hex}.jpg"
    return _guardar(nombre, contenido, MIME)


def leer(nombre):
    return _leer(nombre)


def eliminar(nombre):
    _eliminar(nombre)
