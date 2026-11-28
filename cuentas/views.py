import io

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from administracion.auditoria import registrar
from administracion.servicios import avisar_nuevo_profesional

from .autenticacion import verificar_credenciales
from .forms import (
    ConsultaForm,
    FichaClinicaForm,
    InicioSesionForm,
    RegistroPacienteForm,
    RegistroProfesionalForm,
)
from .models import FichaClinica, Profesional, Usuario, normalizar_comuna

PLANTILLAS_INICIO = {
    Usuario.Rol.PACIENTE: "cuentas/inicio_paciente.html",
    Usuario.Rol.PROFESIONAL: "cuentas/inicio_profesional.html",
    Usuario.Rol.ADMINISTRADOR: "cuentas/inicio_administrador.html",
}


def bienvenida(request):
    """La raiz del sitio nunca muestra contenido: lleva al login o al panel."""
    if request.user.is_authenticated:
        return redirect("cuentas:inicio")
    return redirect("cuentas:login")


def iniciar_sesion(request):
    if request.user.is_authenticated:
        return redirect("cuentas:inicio")

    # Solo cambia el mensaje lateral y el enlace de registro.
    # La autenticacion es identica: el rol lo define la cuenta, no esta pestana.
    tipo = request.GET.get("tipo", "paciente")
    if tipo not in ("paciente", "profesional"):
        tipo = "paciente"

    form = InicioSesionForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        usuario, error = verificar_credenciales(
            request,
            form.cleaned_data["email"],
            form.cleaned_data["password"],
        )
        if usuario:
            login(request, usuario)
            siguiente = request.POST.get("next") or request.GET.get("next")
            if siguiente and url_has_allowed_host_and_scheme(siguiente, {request.get_host()}):
                return redirect(siguiente)
            return redirect("cuentas:inicio")
        form.add_error(None, error)

    return render(
        request,
        "cuentas/login.html",
        {"form": form, "next": request.GET.get("next", ""), "tipo": tipo},
    )


def registro_paciente(request):
    if request.user.is_authenticated:
        return redirect("cuentas:inicio")

    form = RegistroPacienteForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        usuario = form.save()
        registrar(usuario, "REGISTRO", "cuenta")
        login(request, usuario)
        messages.success(request, "¡Tu cuenta fue creada con éxito!")
        return redirect("cuentas:inicio")

    return render(request, "cuentas/registro_paciente.html", {"form": form})


def registro_profesional(request):
    if request.user.is_authenticated:
        return redirect("cuentas:inicio")

    form = RegistroProfesionalForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        usuario = form.save()
        registrar(usuario, "REGISTRO", "cuenta")
        avisar_nuevo_profesional(usuario.profesional)
        messages.info(
            request,
            "Tu cuenta fue creada y quedó pendiente de verificación. "
            "Podrás ingresar cuando un administrador la apruebe.",
        )
        return redirect("cuentas:login")

    return render(request, "cuentas/registro_profesional.html", {"form": form})


@login_required
def inicio(request):
    plantilla = PLANTILLAS_INICIO.get(request.user.rol, "cuentas/inicio_paciente.html")
    return render(request, plantilla, _datos_del_panel(request.user))


def _datos_del_panel(usuario):
    """Resumen que alimenta el panel de cada rol. Solo lecturas.

    Las importaciones van dentro para no crear un ciclo:
    agenda.models ya importa cuentas.models.
    """
    from agenda.models import Cita, Horario
    from agenda.servicios import ESTADOS_VIGENTES, puede_ver_historial
    from evaluaciones.grafico import evolucion
    from evaluaciones.models import Evaluacion

    ahora = timezone.now()

    if usuario.rol == Usuario.Rol.PACIENTE:
        evaluaciones = Evaluacion.objects.filter(paciente=usuario)
        citas = Cita.objects.filter(paciente=usuario).select_related(
            "horario__profesional__usuario"
        )
        proxima = citas.filter(
            estado__in=ESTADOS_VIGENTES, horario__inicio__gte=ahora
        ).order_by("horario__inicio").first()
        return {
            "hoy": timezone.localdate(),
            "ultima_evaluacion": evaluaciones.first(),
            "total_evaluaciones": evaluaciones.count(),
            # Chispa de la tarjeta de resumen: misma fuente que el grafico
            # grande del historial, para que no puedan contradecirse.
            "evolucion": evolucion(list(evaluaciones.filter(riesgo__isnull=False))),
            "proxima_cita": proxima,
            "profesional_de_turno": proxima.horario.profesional if proxima else None,
            # Columna derecha: lo que el paciente declara para su profesional.
            "ficha": FichaClinica.objects.filter(paciente=usuario).first(),
        }

    if usuario.rol == Usuario.Rol.PROFESIONAL:
        profesional = getattr(usuario, "profesional", None)
        if profesional is None:
            return {}
        citas = Cita.objects.filter(horario__profesional=profesional).select_related(
            "paciente", "horario"
        )
        vigentes = citas.filter(estado__in=ESTADOS_VIGENTES, horario__fin__gte=ahora)
        proxima = vigentes.order_by("horario__inicio").first()

        # Columna derecha: el paciente de la proxima cita.
        # El acceso al historial lo decide agenda.servicios, no esta vista.
        paciente = proxima.paciente if proxima else None
        evaluacion_del_paciente = None
        ficha_del_paciente = None
        acceso = bool(paciente) and puede_ver_historial(usuario, paciente)
        if acceso:
            evaluacion_del_paciente = Evaluacion.objects.filter(
                paciente=paciente,
                estado=Evaluacion.Estado.REPORTE_DISPONIBLE,
            ).first()
            # La ficha sigue la misma regla que el historial: sin cita vigente, no se ve.
            ficha_del_paciente = FichaClinica.objects.filter(paciente=paciente).first()

        return {
            "hoy": timezone.localdate(),
            "profesional": profesional,
            "por_confirmar": citas.filter(
                estado=Cita.Estado.PENDIENTE_CONFIRMACION, horario__fin__gte=ahora
            ).count(),
            "citas_proximas": vigentes.count(),
            "proxima_cita": proxima,
            "horas_libres": Horario.objects.filter(
                profesional=profesional,
                estado=Horario.Estado.DISPONIBLE,
                inicio__gte=ahora,
            ).count(),
            "paciente_de_turno": paciente,
            "evaluacion_del_paciente": evaluacion_del_paciente,
            "ficha_del_paciente": ficha_del_paciente,
            "puede_ver_historial": acceso,
        }

    return {}


@login_required
def mi_ficha(request):
    """El paciente declara sus datos. Nadie mas los edita."""
    if request.user.rol != Usuario.Rol.PACIENTE:
        return redirect("cuentas:inicio")

    ficha, _ = FichaClinica.objects.get_or_create(paciente=request.user)
    form = FichaClinicaForm(
        request.POST or None,
        request.FILES or None,
        instance=ficha,
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        _guardar_foto(request.user, form)
        messages.success(request, "Tus datos quedaron guardados.")
        return redirect("cuentas:inicio")

    return render(request, "cuentas/mi_ficha.html", {"form": form})


def _guardar_foto(usuario, form):
    """Aplica al usuario la foto nueva, o quita la que tenía.

    La anterior se borra recién cuando la nueva ya está en disco: si el
    guardado falla a medias, es preferible un archivo huérfano a un perfil
    sin foto.
    """
    from .retratos import eliminar, guardar

    anterior = usuario.retrato
    if form.cleaned_data.get("quitar_foto"):
        usuario.retrato = ""
    elif getattr(form, "retrato", None):
        usuario.retrato = guardar(usuario.pk, form.retrato)
    else:
        return

    usuario.save(update_fields=["retrato"])
    if anterior and anterior != usuario.retrato:
        eliminar(anterior)


@login_required
def mi_consulta(request):
    """El profesional declara donde atiende. Es lo que el paciente ve para llegar."""
    if request.user.rol != Usuario.Rol.PROFESIONAL:
        return redirect("cuentas:inicio")

    profesional = getattr(request.user, "profesional", None)
    if profesional is None:
        return redirect("cuentas:inicio")

    form = ConsultaForm(
        request.POST or None,
        request.FILES or None,
        instance=profesional,
    )
    if request.method == "POST" and form.is_valid():
        _guardar_consulta(request, form, profesional)
        return redirect("cuentas:inicio")

    return render(
        request,
        "cuentas/mi_consulta.html",
        {"form": form, "profesional": profesional},
    )


def _guardar_consulta(request, form, profesional):
    """Guarda la consulta, la foto y las coordenadas, en ese orden.

    El geocodificador va al final y no puede tumbar el guardado: si no
    responde, lo que el profesional escribió ya quedó grabado y solo se
    pierde el mapa, que se avisa.
    """
    from .geocodificacion import coordenadas

    lugar_anterior = Profesional.objects.values_list(
        "direccion", "comuna", "centro"
    ).get(pk=profesional.pk)

    consulta = form.save(commit=False)
    # La comuna se compara normalizada, igual que se guarda. Sin esto
    # "Viña del Mar" guardada como "Viña Del Mar" parecía un lugar nuevo
    # en cada guardado, y se pedían coordenadas que ya teníamos.
    cambio_el_lugar = (
        consulta.direccion,
        normalizar_comuna(consulta.comuna),
        consulta.centro,
    ) != (
        lugar_anterior[0],
        normalizar_comuna(lugar_anterior[1]),
        lugar_anterior[2],
    )

    if cambio_el_lugar:
        consulta.latitud = consulta.longitud = None

    consulta.save()
    _guardar_foto(request.user, form)

    # Se geocodifica si el lugar cambió **o si todavía no hay coordenadas**.
    # Sin la segunda condición, quien ya tenía dirección guardada de antes
    # nunca llegaba a tenerlas: guardaba, no cambiaba nada, y no se pedían.
    hay_que_ubicar = cambio_el_lugar or not consulta.esta_ubicado
    if hay_que_ubicar and consulta.tiene_direccion:
        punto = coordenadas(f"{consulta.ubicacion}, Chile")
        if punto:
            consulta.latitud, consulta.longitud = punto
            consulta.save(update_fields=["latitud", "longitud"])
            messages.success(
                request,
                "Listo: tus pacientes ya pueden ver tu consulta en el mapa.",
            )
            return
        messages.warning(
            request,
            "Guardamos tus datos, pero no pudimos ubicar esa dirección en el "
            "mapa. Revisa que la calle y el número estén bien escritos.",
        )
        return

    messages.success(request, "Tus datos quedaron guardados.")


@login_required
def retrato(request, pk):
    """La foto de una persona, con reglas distintas según de quién sea.

    La del profesional verificado la ve cualquiera con sesión: está en el
    directorio y para eso la subió. La del paciente es dato suyo, así que
    solo la ve él mismo y un profesional con una cita vigente, la misma
    regla que gobierna su ficha y su historial.
    """
    from agenda.servicios import puede_ver_historial

    from .retratos import MIME, leer

    persona = get_object_or_404(Usuario, pk=pk)
    if not persona.retrato:
        raise Http404

    if persona.rol == Usuario.Rol.PROFESIONAL:
        permitido = Profesional.objects.filter(pk=persona.pk, verificado=True).exists()
    elif persona.pk == request.user.pk:
        permitido = True
    else:
        permitido = puede_ver_historial(request.user, persona)

    if not permitido:
        raise Http404

    try:
        contenido = leer(persona.retrato)
    except (FileNotFoundError, OSError):
        raise Http404

    respuesta = FileResponse(io.BytesIO(contenido), content_type=MIME)
    # El nombre del archivo lleva un uuid: si cambia la foto, cambia la URL,
    # así que se puede cachear sin riesgo de servir una cara vieja.
    respuesta["Cache-Control"] = "private, max-age=86400"
    return respuesta


@require_POST
def cerrar_sesion(request):
    registrar(request.user if request.user.is_authenticated else None, "CIERRE_SESION", "cuenta")
    logout(request)
    messages.info(request, "Cerraste sesión correctamente.")
    return redirect("cuentas:login")
