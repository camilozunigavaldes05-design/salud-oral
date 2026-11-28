"""Filtro del directorio de profesionales.

El paciente llega sabiendo dos cosas: dónde puede ir y qué le duele. El
filtro traduce eso a región, comuna, especialidad y momento del día.

Todo viaja por GET para que una búsqueda se pueda compartir y recargar, y
para que el botón "atrás" devuelva la misma lista.
"""

from datetime import time, timedelta

from django import forms
from django.utils import timezone

from cuentas.models import Especialidad, Profesional, Region

# Tramos del día. Las fronteras son las de una jornada clínica normal:
# la mañana termina al almuerzo y la tarde al final del horario laboral.
MANANA = (time(0, 0), time(13, 0))
TARDE = (time(13, 0), time(18, 0))
NOCHE = (time(18, 0), time(23, 59, 59))

TRAMOS = {
    "MANANA": ("En la mañana (hasta 13:00)", MANANA),
    "TARDE": ("En la tarde (13:00 a 18:00)", TARDE),
    "NOCHE": ("Después de las 18:00", NOCHE),
}

# Cuántos días hacia adelante mirar.
PLAZOS = {
    "3": ("En los próximos 3 días", 3),
    "7": ("En los próximos 7 días", 7),
    "30": ("En el próximo mes", 30),
}


def comunas_con_profesionales():
    """Las comunas que existen de verdad, para no ofrecer filtros vacíos.

    Sale de la base y no de una lista de las 346 comunas de Chile: el
    paciente solo puede elegir donde hay alguien atendiendo.
    """
    return sorted(
        valor
        for valor in Profesional.objects.filter(verificado=True)
        .values_list("comuna", flat=True)
        .distinct()
        if valor
    )


class FiltroDirectorioForm(forms.Form):
    """Todos los campos opcionales: sin elegir nada se ve el directorio completo."""

    region = forms.ChoiceField(label="Región", required=False)
    comuna = forms.ChoiceField(label="Comuna", required=False)
    especialidad = forms.ChoiceField(label="Especialidad", required=False)
    tramo = forms.ChoiceField(label="Momento del día", required=False)
    plazo = forms.ChoiceField(label="Cuándo", required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["region"].choices = [("", "Cualquier región")] + Region.choices
        self.fields["comuna"].choices = [("", "Cualquier comuna")] + [
            (comuna, comuna) for comuna in comunas_con_profesionales()
        ]
        self.fields["especialidad"].choices = [
            ("", "Cualquier especialidad")
        ] + Especialidad.choices
        self.fields["tramo"].choices = [("", "A cualquier hora")] + [
            (clave, etiqueta) for clave, (etiqueta, _) in TRAMOS.items()
        ]
        self.fields["plazo"].choices = [("", "Cuando sea")] + [
            (clave, etiqueta) for clave, (etiqueta, _) in PLAZOS.items()
        ]

    @property
    def activos(self):
        """Cuántos filtros puso el paciente, para poder ofrecerle limpiarlos."""
        if not self.is_valid():
            return 0
        return sum(1 for valor in self.cleaned_data.values() if valor)

    def acotar_horarios(self, horarios):
        """Recorta los horarios disponibles al momento que pidió el paciente.

        Se filtra sobre los horarios y no sobre los profesionales porque la
        pregunta real es "¿quién tiene una hora el jueves en la mañana?".
        """
        if not self.is_valid():
            return horarios

        plazo = self.cleaned_data.get("plazo")
        if plazo:
            _, dias = PLAZOS[plazo]
            horarios = horarios.filter(
                inicio__lt=timezone.now() + timedelta(days=dias)
            )

        tramo = self.cleaned_data.get("tramo")
        if tramo:
            _, (desde, hasta) = TRAMOS[tramo]
            # __time compara la hora local del bloque, no la UTC guardada.
            horarios = horarios.filter(inicio__time__gte=desde, inicio__time__lt=hasta)

        return horarios

    def acotar_profesionales(self, profesionales):
        """Recorta por dónde atiende y de qué es."""
        if not self.is_valid():
            return profesionales

        region = self.cleaned_data.get("region")
        if region:
            profesionales = profesionales.filter(region=region)

        comuna = self.cleaned_data.get("comuna")
        if comuna:
            profesionales = profesionales.filter(comuna__iexact=comuna)

        especialidad = self.cleaned_data.get("especialidad")
        if especialidad:
            profesionales = profesionales.filter(especialidad=especialidad)

        return profesionales

    def como_consulta(self):
        """Los filtros puestos, como cadena para pegar a un enlace."""
        if not self.is_valid():
            return ""
        partes = [
            f"{campo}={valor}"
            for campo, valor in self.cleaned_data.items()
            if valor
        ]
        return "&".join(partes)
