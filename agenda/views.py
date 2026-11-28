from itertools import groupby

from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from cuentas.models import Profesional, Usuario
from cuentas.permisos import profesional_verificado, requiere_rol

from .calendario import PASOS, ancla_del_mes, dia_valido, franjas, mes, paso_valido
from .filtros import FiltroDirectorioForm
from .forms import CancelarCitaForm, HorarioForm, ReprogramarCitaForm
from .models import BloqueoTemporal, Cita, Horario
from .servicios import (
    ESTADOS_VIGENTES,
    AgendaError,
    bloquear_horario,
    cancelar_cita,
    confirmar_cita,
    confirmar_solicitud,
    crear_horarios,
    eliminar_horario,
    horarios_disponibles,
    liberar_bloqueo,
    profesionales_disponibles,
    puede_ver_historial,
    reprogramar_cita,
)

solo_pacientes = requiere_rol(Usuario.Rol.PACIENTE)


def _por_dia(horarios):
    return [
        (dia, list(grupo))
        for dia, grupo in groupby(horarios, key=lambda h: timezone.localtime(h.inicio).date())
    ]


@solo_pacientes
def directorio(request):
    """Directorio con filtros. Sin filtros se ve todo, como antes."""
    filtro = FiltroDirectorioForm(request.GET or None)
    profesionales = profesionales_disponibles(filtro)
    return render(
        request,
        "agenda/directorio.html",
        {
            "profesionales": profesionales,
            "filtro": filtro,
            "total": profesionales.count(),
            "hay_filtros": filtro.activos > 0,
            "consulta": filtro.como_consulta(),
        },
    )


@solo_pacientes
def horarios_profesional(request, pk):
    profesional = get_object_or_404(
        Profesional.objects.select_related("usuario"),
        pk=pk,
        verificado=True,
        usuario__estado=Usuario.Estado.ACTIVA,
    )
    return render(
        request,
        "agenda/horarios_profesional.html",
        {"profesional": profesional, "dias": _por_dia(horarios_disponibles(profesional))},
    )


@require_POST
@solo_pacientes
def reservar(request, pk):
    horario = get_object_or_404(Horario, pk=pk)
    try:
        bloqueo = bloquear_horario(request.user, horario.pk)
    except AgendaError as error:
        messages.error(request, str(error))
        return redirect("agenda:horarios_profesional", pk=horario.profesional_id)
    return redirect("agenda:resumen", pk=bloqueo.pk)


@solo_pacientes
def resumen(request, pk):
    bloqueo = get_object_or_404(
        BloqueoTemporal.objects.select_related("horario__profesional__usuario"),
        pk=pk,
        paciente=request.user,
    )
    if request.method == "POST":
        try:
            cita = confirmar_solicitud(bloqueo)
        except AgendaError as error:
            messages.error(request, str(error))
            return redirect("agenda:horarios_profesional", pk=bloqueo.horario.profesional_id)
        messages.success(
            request,
            "Tu solicitud fue enviada. Te avisaremos cuando el profesional la confirme.",
        )
        return redirect("agenda:mis_citas")

    vigente = (
        bloqueo.estado == BloqueoTemporal.Estado.VIGENTE and bloqueo.expira_en > timezone.now()
    )
    if not vigente:
        messages.error(
            request,
            "Pasaron más de 15 minutos y el horario se liberó. Vuelve a elegir un horario.",
        )
        return redirect("agenda:horarios_profesional", pk=bloqueo.horario.profesional_id)
    segundos = int((bloqueo.expira_en - timezone.now()).total_seconds())
    return render(request, "agenda/resumen.html", {"bloqueo": bloqueo, "segundos": segundos})


@require_POST
@solo_pacientes
def soltar(request, pk):
    bloqueo = get_object_or_404(BloqueoTemporal, pk=pk, paciente=request.user)
    liberar_bloqueo(bloqueo)
    messages.info(request, "Liberaste el horario.")
    return redirect("agenda:horarios_profesional", pk=bloqueo.horario.profesional_id)


@solo_pacientes
def mis_citas(request):
    citas = Cita.objects.filter(paciente=request.user).select_related(
        "horario__profesional__usuario"
    ).order_by("-horario__inicio")
    return render(request, "agenda/mis_citas.html", {"citas": citas})


@profesional_verificado
def mis_horarios(request):
    """Calendario del mes, grilla de horas del dia elegido y lo publicado.

    El dia, el mes y el largo de la franja viajan por la URL para que el
    estado de la pantalla se pueda compartir y recargar. Al publicar se
    vuelve al mismo dia, que es donde el profesional sigue trabajando.
    """
    profesional = request.user.profesional
    hoy = timezone.localdate()

    paso = paso_valido(request.POST.get("paso") or request.GET.get("cada"))
    dia = dia_valido(request.POST.get("fecha") or request.GET.get("dia"), hoy) or hoy

    form = HorarioForm(request.POST or None, paso=paso)
    if request.method == "POST" and form.is_valid():
        try:
            creados = crear_horarios(profesional, form.bloques)
        except AgendaError as error:
            form.add_error(None, str(error))
        else:
            cantidad = len(creados)
            messages.success(
                request,
                "Se publicó 1 hora." if cantidad == 1 else f"Se publicaron {cantidad} horas.",
            )
            return redirect(f"{reverse('agenda:mis_horarios')}?dia={dia}&cada={paso}")

    horarios = (
        Horario.objects.filter(profesional=profesional, fin__gt=timezone.now())
        .prefetch_related("citas__paciente")
        .order_by("inicio")
    )
    for horario in horarios:
        horario.cita_vigente = next(
            (cita for cita in horario.citas.all() if cita.estado in ESTADOS_VIGENTES),
            None,
        )

    del_dia = [h for h in horarios if timezone.localtime(h.inicio).date() == dia]
    return render(
        request,
        "agenda/mis_horarios.html",
        {
            "form": form,
            "dias": _por_dia(horarios),
            "hoy": hoy,
            "dia": dia,
            "paso": paso,
            "pasos": PASOS,
            "mes": mes(ancla_del_mes(request.GET.get("mes") or dia.strftime("%Y-%m"), hoy),
                       hoy, _conteos_por_dia(horarios)),
            "franjas": _franjas_con_estado(dia, paso, del_dia),
            "publicadas_del_dia": del_dia,
        },
    )


def _conteos_por_dia(horarios):
    """fecha -> (libres, reservados), para los puntos del calendario."""
    conteos = {}
    for horario in horarios:
        fecha = timezone.localtime(horario.inicio).date()
        libres, reservados = conteos.get(fecha, (0, 0))
        if horario.cita_vigente:
            conteos[fecha] = (libres, reservados + 1)
        else:
            conteos[fecha] = (libres + 1, reservados)
    return conteos


def _franjas_con_estado(dia, paso, publicadas):
    """Las franjas de la jornada, cada una con por qué se puede o no marcar.

    Una franja ocupada no es marcable: se muestra con lo que ya hay ahi,
    asi el profesional ve su dia completo en vez de adivinar que choca.
    """
    ahora = timezone.now()
    resultado = []
    for inicio, fin in franjas(dia, paso):
        choque = next(
            (h for h in publicadas if h.inicio < fin and h.fin > inicio),
            None,
        )
        if choque is not None:
            estado = "RESERVADO" if choque.cita_vigente else "DISPONIBLE"
        elif inicio <= ahora:
            estado = "PASADO"
        else:
            estado = None
        resultado.append({
            "valor": timezone.localtime(inicio).strftime("%H:%M"),
            "inicio": inicio,
            "fin": fin,
            "estado": estado,
            "libre": estado is None,
            "horario": choque,
        })
    return resultado


@require_POST
@profesional_verificado
def borrar_horario(request, pk):
    horario = get_object_or_404(Horario, pk=pk, profesional=request.user.profesional)
    try:
        eliminar_horario(horario, request.user)
    except AgendaError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, "El bloque fue eliminado.")
    return redirect("agenda:mis_horarios")


@profesional_verificado
def citas_profesional(request):
    citas = Cita.objects.filter(horario__profesional=request.user.profesional).select_related(
        "paciente", "horario"
    )
    ver = request.GET.get("ver", "proximas")
    if ver == "todas":
        citas = citas.order_by("-horario__inicio")
    else:
        citas = citas.filter(
            estado__in=ESTADOS_VIGENTES,
            horario__fin__gte=timezone.now(),
        ).order_by("horario__inicio")
    return render(request, "agenda/citas_profesional.html", {"citas": citas, "ver": ver})


def _cita_del_profesional(request, pk):
    return get_object_or_404(
        Cita.objects.select_related("paciente", "horario__profesional__usuario"),
        pk=pk,
        horario__profesional=request.user.profesional,
    )


@profesional_verificado
def detalle_cita(request, pk):
    cita = _cita_del_profesional(request, pk)
    return render(
        request,
        "agenda/detalle_cita.html",
        {
            "cita": cita,
            "cancelar_form": CancelarCitaForm(),
            "reprogramar_form": ReprogramarCitaForm(
                horarios=horarios_disponibles(request.user.profesional)
            ),
            "ver_historial": puede_ver_historial(request.user, cita.paciente),
        },
    )


@require_POST
@profesional_verificado
def accion_cita(request, pk, accion):
    if accion not in ("confirmar", "reprogramar", "cancelar"):
        raise Http404
    cita = _cita_del_profesional(request, pk)
    profesional = request.user.profesional
    try:
        if accion == "confirmar":
            confirmar_cita(cita, profesional)
            messages.success(request, "La cita fue confirmada y se avisó al paciente.")
        elif accion == "reprogramar":
            form = ReprogramarCitaForm(
                request.POST,
                horarios=horarios_disponibles(profesional),
            )
            if not form.is_valid():
                raise AgendaError("El nuevo bloque no está disponible. Elige otro bloque de tu agenda.")
            reprogramar_cita(cita, profesional, int(form.cleaned_data["nuevo_horario"]))
            messages.success(request, "La cita fue reprogramada y se avisó al paciente.")
        elif accion == "cancelar":
            form = CancelarCitaForm(request.POST)
            if not form.is_valid():
                raise AgendaError("Escribe el motivo de la cancelación.")
            cancelar_cita(cita, profesional, form.cleaned_data["motivo"])
            messages.success(request, "La cita fue cancelada y el bloque quedó disponible.")
    except AgendaError as error:
        messages.error(request, str(error))
    return redirect("agenda:detalle_cita", pk=cita.pk)
