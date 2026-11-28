import io

from django import forms
from django.core.exceptions import ValidationError
from PIL import Image

TAMANO_MAXIMO = 10 * 1024 * 1024
FORMATOS_PERMITIDOS = {
    "JPEG": ("jpg", "image/jpeg"),
    "PNG": ("png", "image/png"),
}


class NuevaEvaluacionForm(forms.Form):
    acepta = forms.BooleanField(
        label=(
            "Entiendo que el resultado es orientativo y no reemplaza el diagnóstico "
            "de un profesional de la salud oral."
        ),
        error_messages={"required": "Debes aceptar este aviso para iniciar la evaluación."},
    )
    imagen = forms.FileField(
        label="Fotografía de tu boca",
        help_text="Formato JPEG o PNG, de hasta 10 MB.",
        error_messages={
            "required": "Toma o elige una fotografía para continuar.",
            "empty": "El archivo está vacío. Toma o elige otra fotografía.",
        },
        # accept="image/*" y no la lista de tipos: con tipos explícitos
        # algunos Android esconden la cámara del selector, que es justo lo
        # que el paciente necesita acá. El formato se sigue validando en el
        # servidor abriendo la imagen, que es lo único de fiar.
        widget=forms.FileInput(attrs={
            "accept": "image/*",
            "class": "visually-hidden",
        }),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Frontal: el paciente se fotografía su propia boca y necesita
        # verse en la pantalla para encuadrar la zona que le molesta. Con
        # la trasera estaría apuntando a ciegas. Quien tenga una foto
        # tomada por otra persona usa el otro botón.
        self.fields["imagen"].camara = "user"
        # Son dos <input> para un solo dato: basta con que uno traiga
        # archivo, así que ninguno puede declararse `required` sin mentir.
        # El formulario lleva `novalidate`, pero si alguien se lo quitara,
        # un `required` en el input oculto bloquearía el envío con un
        # mensaje que nadie puede ver. El servidor lo sigue exigiendo.
        self.fields["imagen"].widget.use_required_attribute = (
            lambda initial: False
        )

    def clean_imagen(self):
        archivo = self.cleaned_data["imagen"]
        if archivo.size > TAMANO_MAXIMO:
            raise ValidationError("La imagen pesa más de 10 MB. Elige una foto más liviana.")

        contenido = archivo.read()
        try:
            with Image.open(io.BytesIO(contenido)) as imagen:
                formato = imagen.format
                imagen.verify()
        except Exception:
            raise ValidationError(
                "El archivo no es una imagen válida. Usa una foto en formato JPEG o PNG."
            )

        if formato not in FORMATOS_PERMITIDOS:
            raise ValidationError("Formato no permitido. Usa una foto en formato JPEG o PNG.")

        self.contenido = contenido
        self.extension, self.mime = FORMATOS_PERMITIDOS[formato]
        return archivo
