from datetime import datetime, time, timedelta

from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from .calendario import paso_valido

DURACIONES = [
    ("", "Un solo bloque"),
    ("30", "Bloques de 30 minutos"),
    ("45", "Bloques de 45 minutos"),
    ("60", "Bloques de 1 hora"),
]


class HorarioForm(forms.Form):
    """Publica bloques de atención, por franjas marcadas o por rango.

    Las franjas son la forma normal: el profesional pincha las horas en la
    grilla del día y cada una es un bloque. Permiten huecos, que el rango
    no, porque nadie atiende de corrido de 9 a 7.

    El rango sigue aceptándose para abrir muchas horas de una sola vez
    ("de 9 a 13 cada 30 minutos") sin pinchar ocho casillas.

    Se exige uno de los dos, no los dos. `bloques` queda con los pares
    (inicio, fin) que la vista le pasa al servicio.
    """

    fecha = forms.DateField(label="Fecha", widget=forms.DateInput(attrs={"type": "date"}))
    franjas = forms.MultipleChoiceField(
        label="Horas",
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )
    hora_inicio = forms.TimeField(
        label="Desde",
        required=False,
        widget=forms.TimeInput(attrs={"type": "time"}),
    )
    hora_fin = forms.TimeField(
        label="Hasta",
        required=False,
        widget=forms.TimeInput(attrs={"type": "time"}),
    )
    duracion = forms.ChoiceField(
        label="Dividir en",
        choices=DURACIONES,
        required=False,
    )

    def __init__(self, *args, paso=None, **kwargs):
        """`paso` define qué franjas se aceptan; sin él no se valida ninguna.

        Las opciones se declaran en el servidor para que no sirva mandar
        una hora cualquiera por POST.
        """
        super().__init__(*args, **kwargs)
        self.paso = paso_valido(paso)
        self.fields["franjas"].choices = [
            (f"{h:02d}:{m:02d}", f"{h:02d}:{m:02d}")
            for h, m in self._horas_de_la_jornada(self.paso)
        ]

    @staticmethod
    def _horas_de_la_jornada(paso):
        from .calendario import JORNADA_FIN, JORNADA_INICIO

        actual = datetime.combine(datetime.today(), JORNADA_INICIO)
        tope = datetime.combine(datetime.today(), JORNADA_FIN)
        salto = timedelta(minutes=paso)
        while actual + salto <= tope:
            yield actual.hour, actual.minute
            actual += salto

    def clean(self):
        datos = super().clean()
        fecha = datos.get("fecha")
        if not fecha:
            return datos

        marcadas = datos.get("franjas") or []
        hora_inicio = datos.get("hora_inicio")
        hora_fin = datos.get("hora_fin")

        if marcadas and (hora_inicio or hora_fin):
            raise ValidationError(
                "Elige las horas en la grilla o usa el rango, pero no las dos cosas."
            )

        if marcadas:
            self.bloques = self._desde_franjas(fecha, marcadas)
        elif hora_inicio and hora_fin:
            self.bloques = self._desde_rango(fecha, hora_inicio, hora_fin, datos)
        else:
            raise ValidationError("Marca al menos una hora.")

        return datos

    def _desde_franjas(self, fecha, marcadas):
        duracion = timedelta(minutes=self.paso)
        ahora = timezone.now()
        bloques = []
        for valor in sorted(marcadas):
            h, m = (int(parte) for parte in valor.split(":"))
            inicio = timezone.make_aware(datetime.combine(fecha, time(h, m)))
            if inicio <= ahora:
                raise ValidationError("No puedes registrar bloques en una fecha u hora pasada.")
            bloques.append((inicio, inicio + duracion))
        return bloques

    def _desde_rango(self, fecha, hora_inicio, hora_fin, datos):
        inicio = timezone.make_aware(datetime.combine(fecha, hora_inicio))
        fin = timezone.make_aware(datetime.combine(fecha, hora_fin))
        if fin <= inicio:
            raise ValidationError("La hora de término debe ser posterior a la hora de inicio.")
        if inicio <= timezone.now():
            raise ValidationError("No puedes registrar bloques en una fecha u hora pasada.")

        minutos = int(datos.get("duracion") or 0)
        if not minutos:
            return [(inicio, fin)]

        paso = timedelta(minutes=minutos)
        bloques = []
        actual = inicio
        while actual + paso <= fin:
            bloques.append((actual, actual + paso))
            actual += paso
        if not bloques:
            raise ValidationError("El rango es más corto que la duración elegida.")
        return bloques


class CancelarCitaForm(forms.Form):
    motivo = forms.CharField(
        label="Motivo de la cancelación",
        max_length=200,
        widget=forms.Textarea(attrs={"rows": 3}),
        error_messages={"required": "Escribe el motivo de la cancelación."},
    )


class ReprogramarCitaForm(forms.Form):
    nuevo_horario = forms.ChoiceField(
        label="Nuevo bloque",
        error_messages={"required": "Elige el nuevo bloque."},
    )

    def __init__(self, *args, horarios=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["nuevo_horario"].choices = [("", "Elige un bloque disponible")] + [
            (
                horario.pk,
                f"{timezone.localtime(horario.inicio):%d/%m/%Y %H:%M} - "
                f"{timezone.localtime(horario.fin):%H:%M}",
            )
            for horario in horarios
        ]
