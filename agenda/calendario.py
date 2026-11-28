"""Calendario y franjas horarias para publicar horas de atención.

Todo aquí es cálculo de fechas: ni consulta la base ni sabe de `Horario`.
La vista arma la grilla con estas piezas y después les pega el estado que
saca de la base, así que estas funciones se pueden probar solas.

La jornada no es configurable a propósito. Un profesional que necesite las
03:00 es un caso que no existe todavía, y una hora de inicio y término
editables serían dos campos más que atender sin que nadie los pida.
"""

from calendar import Calendar
from datetime import date, datetime, time, timedelta

from django.utils import timezone

# Extremos de la jornada que ofrece la grilla.
JORNADA_INICIO = time(7, 0)
JORNADA_FIN = time(21, 0)

# Duración de cada franja. La primera es la que viene marcada.
PASOS = (30, 45, 60)
PASO_POR_DEFECTO = PASOS[0]

# Lunes primero, como se lee un calendario en Chile.
CALENDARIO = Calendar(firstweekday=0)
DIAS_CORTOS = ["Lu", "Ma", "Mi", "Ju", "Vi", "Sá", "Do"]

# Hasta cuándo se puede publicar. Un año es de sobra y evita que alguien
# navegue el calendario para siempre.
MESES_ADELANTE = 12


def paso_valido(valor):
    """El paso pedido, o el de por defecto si no es uno de los nuestros."""
    try:
        paso = int(valor)
    except (TypeError, ValueError):
        return PASO_POR_DEFECTO
    return paso if paso in PASOS else PASO_POR_DEFECTO


def _aware(dia, hora):
    return timezone.make_aware(datetime.combine(dia, hora))


def franjas(dia, paso):
    """Las franjas de la jornada de `dia`, en pares (inicio, fin).

    Solo entran las que caben completas: con paso de 45 minutos la última
    termina a las 21:00 justas y no se asoma a las 21:15.
    """
    duracion = timedelta(minutes=paso)
    tope = _aware(dia, JORNADA_FIN)
    actual = _aware(dia, JORNADA_INICIO)
    resultado = []
    while actual + duracion <= tope:
        resultado.append((actual, actual + duracion))
        actual += duracion
    return resultado


def ancla_del_mes(valor, hoy=None):
    """El día 1 del mes pedido como "AAAA-MM", acotado a lo publicable.

    Cualquier basura cae en el mes actual: la grilla siempre tiene qué
    mostrar y nadie ve un error por escribir mal la URL.
    """
    hoy = hoy or timezone.localdate()
    minimo = hoy.replace(day=1)
    maximo = _sumar_meses(minimo, MESES_ADELANTE)
    try:
        anio, mes = str(valor).split("-")
        pedido = date(int(anio), int(mes), 1)
    except (ValueError, AttributeError, TypeError):
        return minimo
    return min(max(pedido, minimo), maximo)


def _sumar_meses(ancla, cuantos):
    indice = ancla.year * 12 + (ancla.month - 1) + cuantos
    return date(indice // 12, indice % 12 + 1, 1)


def mes(ancla, hoy=None, conteos=None):
    """La grilla del mes, lista para la plantilla.

    `conteos` mapea fecha -> (libres, reservados); lo arma la vista desde la
    base. Si falta una fecha, ese día va en cero.
    """
    hoy = hoy or timezone.localdate()
    conteos = conteos or {}
    minimo = hoy.replace(day=1)
    maximo = _sumar_meses(minimo, MESES_ADELANTE)

    semanas = []
    for semana in CALENDARIO.monthdatescalendar(ancla.year, ancla.month):
        celdas = []
        for fecha in semana:
            libres, reservados = conteos.get(fecha, (0, 0))
            celdas.append({
                "fecha": fecha,
                "dia": fecha.day,
                # Los bordes del mes se muestran apagados para no perder
                # la forma de las semanas.
                "del_mes": fecha.month == ancla.month,
                "pasado": fecha < hoy,
                "hoy": fecha == hoy,
                "libres": libres,
                "reservados": reservados,
                "total": libres + reservados,
            })
        semanas.append(celdas)

    anterior = _sumar_meses(ancla, -1)
    siguiente = _sumar_meses(ancla, 1)
    return {
        "ancla": ancla,
        "semanas": semanas,
        "dias_cortos": DIAS_CORTOS,
        # Sin mes anterior no se puede retroceder al pasado.
        "anterior": anterior if anterior >= minimo else None,
        "siguiente": siguiente if siguiente <= maximo else None,
    }


def dia_valido(valor, hoy=None):
    """La fecha pedida en ISO si se puede publicar en ella, o None."""
    hoy = hoy or timezone.localdate()
    try:
        elegido = date.fromisoformat(str(valor))
    except (ValueError, TypeError):
        return None
    if elegido < hoy or elegido > _sumar_meses(hoy.replace(day=1), MESES_ADELANTE + 1):
        return None
    return elegido
