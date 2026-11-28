from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import FichaClinica, Profesional, Usuario

CLAVE = "clave1234"


def crear_paciente(email="paciente@test.cl", **extra):
    return Usuario.objects.create_user(
        email,
        CLAVE,
        first_name="Ana",
        last_name="Pérez",
        **extra,
    )


class RegistroTests(TestCase):
    def datos_paciente(self, **cambios):
        datos = {
            "first_name": "Ana",
            "last_name": "Pérez",
            "email": "ana@test.cl",
            "password1": CLAVE,
            "password2": CLAVE,
        }
        datos.update(cambios)
        return datos

    def test_ca01_registro_paciente_crea_cuenta(self):
        respuesta = self.client.post(reverse("cuentas:registro_paciente"), self.datos_paciente())
        self.assertRedirects(respuesta, reverse("cuentas:inicio"))
        usuario = Usuario.objects.get(email="ana@test.cl")
        self.assertEqual(usuario.rol, Usuario.Rol.PACIENTE)
        self.assertEqual(usuario.estado, Usuario.Estado.ACTIVA)

    def test_ca04_contrasena_se_guarda_con_hash(self):
        self.client.post(reverse("cuentas:registro_paciente"), self.datos_paciente())
        usuario = Usuario.objects.get(email="ana@test.cl")
        self.assertNotEqual(usuario.password, CLAVE)
        self.assertTrue(usuario.check_password(CLAVE))

    def test_correo_repetido_es_rechazado(self):
        crear_paciente("ana@test.cl")
        respuesta = self.client.post(
            reverse("cuentas:registro_paciente"),
            self.datos_paciente(email="ANA@test.cl"),
        )
        self.assertContains(respuesta, "Ya existe una cuenta con este correo.")
        self.assertEqual(Usuario.objects.count(), 1)

    def test_ca05_contrasena_corta_es_rechazada(self):
        respuesta = self.client.post(
            reverse("cuentas:registro_paciente"),
            self.datos_paciente(password1="ab12", password2="ab12"),
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(Usuario.objects.exists())

    def test_ca05_contrasena_sin_numeros_es_rechazada(self):
        respuesta = self.client.post(
            reverse("cuentas:registro_paciente"),
            self.datos_paciente(password1="solamenteletras", password2="solamenteletras"),
        )
        self.assertContains(respuesta, "La contraseña debe incluir letras y números.")
        self.assertFalse(Usuario.objects.exists())

    def test_ca05_contrasena_sin_letras_es_rechazada(self):
        respuesta = self.client.post(
            reverse("cuentas:registro_paciente"),
            self.datos_paciente(password1="48151623", password2="48151623"),
        )
        self.assertContains(respuesta, "La contraseña debe incluir letras y números.")
        self.assertFalse(Usuario.objects.exists())

    def test_contrasenas_distintas_son_rechazadas(self):
        respuesta = self.client.post(
            reverse("cuentas:registro_paciente"),
            self.datos_paciente(password2="otraclave99"),
        )
        self.assertContains(respuesta, "Las contraseñas no coinciden.")
        self.assertFalse(Usuario.objects.exists())

    def test_ca07_registro_publico_no_crea_administradores(self):
        self.client.post(
            reverse("cuentas:registro_paciente"),
            self.datos_paciente(rol="ADMINISTRADOR", is_staff="on", is_superuser="on"),
        )
        usuario = Usuario.objects.get(email="ana@test.cl")
        self.assertEqual(usuario.rol, Usuario.Rol.PACIENTE)
        self.assertFalse(usuario.is_staff)
        self.assertFalse(usuario.is_superuser)

    def test_registro_profesional_queda_pendiente(self):
        datos = self.datos_paciente(
            email="pro@test.cl",
            registro="123456",
            especialidad="GENERAL",
            centro="Clínica Viña",
            comuna="Viña del Mar",
        )
        respuesta = self.client.post(reverse("cuentas:registro_profesional"), datos)
        self.assertRedirects(respuesta, reverse("cuentas:login"))
        usuario = Usuario.objects.get(email="pro@test.cl")
        self.assertEqual(usuario.rol, Usuario.Rol.PROFESIONAL)
        self.assertEqual(usuario.estado, Usuario.Estado.PENDIENTE_VERIFICACION)
        self.assertFalse(usuario.profesional.verificado)


class InicioSesionTests(TestCase):
    def setUp(self):
        self.paciente = crear_paciente()
        self.url = reverse("cuentas:login")

    def ingresar(self, email="paciente@test.cl", password=CLAVE):
        return self.client.post(self.url, {"email": email, "password": password})

    def test_ca02_credenciales_correctas_permiten_ingresar(self):
        respuesta = self.ingresar()
        self.assertRedirects(respuesta, reverse("cuentas:inicio"))
        respuesta = self.client.get(reverse("cuentas:inicio"))
        self.assertTemplateUsed(respuesta, "cuentas/inicio_paciente.html")

    def test_ca02_correo_con_mayusculas_permite_ingresar(self):
        respuesta = self.ingresar(email="PACIENTE@test.cl")
        self.assertRedirects(respuesta, reverse("cuentas:inicio"))

    def test_ca03_credenciales_incorrectas_son_rechazadas(self):
        respuesta = self.ingresar(password="incorrecta1")
        self.assertContains(respuesta, "Correo o contraseña incorrectos.")
        self.paciente.refresh_from_db()
        self.assertEqual(self.paciente.intentos_fallidos, 1)

    def test_correo_inexistente_muestra_mismo_mensaje(self):
        respuesta = self.ingresar(email="nadie@test.cl")
        self.assertContains(respuesta, "Correo o contraseña incorrectos.")

    def test_ca06_cinco_intentos_fallidos_bloquean_15_minutos(self):
        for _ in range(4):
            self.ingresar(password="incorrecta1")
        respuesta = self.ingresar(password="incorrecta1")
        self.assertContains(respuesta, "Tu cuenta está bloqueada")
        self.paciente.refresh_from_db()
        minutos = (self.paciente.bloqueado_hasta - timezone.now()).total_seconds() / 60
        self.assertAlmostEqual(minutos, 15, delta=1)
        respuesta = self.ingresar()
        self.assertContains(respuesta, "Tu cuenta está bloqueada")

    def test_ca06_bloqueo_vencido_permite_ingresar_y_reinicia_contador(self):
        self.paciente.bloqueado_hasta = timezone.now() - timedelta(minutes=1)
        self.paciente.intentos_fallidos = 3
        self.paciente.save()
        respuesta = self.ingresar()
        self.assertRedirects(respuesta, reverse("cuentas:inicio"))
        self.paciente.refresh_from_db()
        self.assertEqual(self.paciente.intentos_fallidos, 0)
        self.assertIsNone(self.paciente.bloqueado_hasta)

    def test_profesional_pendiente_no_puede_ingresar(self):
        usuario = crear_paciente(
            "pro@test.cl",
            rol=Usuario.Rol.PROFESIONAL,
            estado=Usuario.Estado.PENDIENTE_VERIFICACION,
        )
        Profesional.objects.create(
            usuario=usuario,
            registro="1",
            especialidad="GENERAL",
            centro="Centro",
            comuna="Viña del Mar",
        )
        respuesta = self.ingresar(email="pro@test.cl")
        self.assertContains(respuesta, "pendiente de verificación")

    def test_cuenta_suspendida_no_puede_ingresar(self):
        self.paciente.estado = Usuario.Estado.SUSPENDIDA
        self.paciente.save()
        respuesta = self.ingresar()
        self.assertContains(respuesta, "Tu cuenta está suspendida")

    def test_inicio_muestra_pagina_segun_rol(self):
        usuario = crear_paciente("pro@test.cl", rol=Usuario.Rol.PROFESIONAL)
        Profesional.objects.create(
            usuario=usuario,
            registro="2",
            especialidad="GENERAL",
            centro="Centro",
            comuna="Viña del Mar",
        )
        self.ingresar(email="pro@test.cl")
        respuesta = self.client.get(reverse("cuentas:inicio"))
        self.assertTemplateUsed(respuesta, "cuentas/inicio_profesional.html")

    def test_inicio_exige_sesion(self):
        respuesta = self.client.get(reverse("cuentas:inicio"))
        self.assertRedirects(respuesta, f"{self.url}?next={reverse('cuentas:inicio')}")

    def test_cerrar_sesion(self):
        self.ingresar()
        respuesta = self.client.post(reverse("cuentas:logout"))
        self.assertRedirects(respuesta, reverse("cuentas:login"))
        respuesta = self.client.get(reverse("cuentas:inicio"))
        self.assertEqual(respuesta.status_code, 302)


class FichaClinicaTests(TestCase):
    """La ficha que el paciente declara y que el profesional lee."""

    def setUp(self):
        self.paciente = crear_paciente()
        self.url = reverse("cuentas:mi_ficha")

    def datos(self, **cambios):
        datos = {
            "estatura_cm": "172",
            "peso_kg": "68.5",
            "molestias": "Una llaga en la lengua que no cierra.",
            "desde_cuando": "hace tres semanas",
        }
        datos.update(cambios)
        return datos

    def test_el_paciente_guarda_su_ficha(self):
        self.client.force_login(self.paciente)
        respuesta = self.client.post(self.url, self.datos())
        self.assertRedirects(respuesta, reverse("cuentas:inicio"))
        ficha = FichaClinica.objects.get(paciente=self.paciente)
        self.assertEqual(ficha.estatura_cm, 172)
        self.assertEqual(str(ficha.peso_kg), "68.5")
        self.assertIn("llaga", ficha.molestias)

    def test_todos_los_campos_son_opcionales(self):
        self.client.force_login(self.paciente)
        respuesta = self.client.post(
            self.url,
            {"estatura_cm": "", "peso_kg": "", "molestias": "", "desde_cuando": ""},
        )
        self.assertRedirects(respuesta, reverse("cuentas:inicio"))
        ficha = FichaClinica.objects.get(paciente=self.paciente)
        self.assertIsNone(ficha.estatura_cm)
        self.assertFalse(ficha.tiene_datos)

    def test_estatura_fuera_de_rango_se_rechaza_sin_corromper_lo_guardado(self):
        self.client.force_login(self.paciente)
        self.client.post(self.url, self.datos())
        respuesta = self.client.post(self.url, self.datos(estatura_cm="900"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(FichaClinica.objects.get(paciente=self.paciente).estatura_cm, 172)

    def test_un_profesional_no_entra_a_la_ficha(self):
        profesional = crear_paciente("pro@test.cl", rol=Usuario.Rol.PROFESIONAL)
        self.client.force_login(profesional)
        respuesta = self.client.get(self.url)
        self.assertRedirects(respuesta, reverse("cuentas:inicio"))

    def test_visitante_debe_iniciar_sesion(self):
        respuesta = self.client.get(self.url)
        self.assertRedirects(respuesta, f"{reverse('cuentas:login')}?next={self.url}")


class FichaVisibleParaElProfesionalTests(TestCase):
    """La ficha sigue la misma regla de acceso que el historial de evaluaciones."""

    def setUp(self):
        from agenda.models import Cita, Horario

        self.Cita = Cita
        self.paciente = crear_paciente()
        FichaClinica.objects.create(
            paciente=self.paciente,
            estatura_cm=172,
            molestias="Una llaga en la lengua que no cierra.",
        )
        usuario = crear_paciente("pro@test.cl", rol=Usuario.Rol.PROFESIONAL)
        self.profesional = Profesional.objects.create(
            usuario=usuario,
            registro="99",
            especialidad="GENERAL",
            centro="Centro",
            comuna="Viña del Mar",
            verificado=True,
        )
        inicio = timezone.now() + timedelta(days=2)
        horario = Horario.objects.create(
            profesional=self.profesional,
            inicio=inicio,
            fin=inicio + timedelta(minutes=30),
            estado=Horario.Estado.RESERVADO,
        )
        self.cita = Cita.objects.create(
            paciente=self.paciente,
            horario=horario,
            estado=Cita.Estado.CONFIRMADA,
        )
        self.client.force_login(usuario)

    def test_con_cita_vigente_el_profesional_ve_la_ficha(self):
        respuesta = self.client.get(reverse("cuentas:inicio"))
        self.assertContains(respuesta, "llaga")
        self.assertContains(respuesta, "172 cm")

    def test_sin_cita_vigente_el_profesional_no_ve_la_ficha(self):
        self.cita.estado = self.Cita.Estado.CANCELADA
        self.cita.save()
        respuesta = self.client.get(reverse("cuentas:inicio"))
        self.assertNotContains(respuesta, "llaga")

    def test_otro_profesional_no_ve_la_ficha(self):
        otro = crear_paciente("otro@test.cl", rol=Usuario.Rol.PROFESIONAL)
        Profesional.objects.create(
            usuario=otro,
            registro="100",
            especialidad="GENERAL",
            centro="Otro",
            comuna="Valparaíso",
            verificado=True,
        )
        self.client.force_login(otro)
        respuesta = self.client.get(reverse("cuentas:inicio"))
        self.assertNotContains(respuesta, "llaga")


class UbicacionDeLaConsultaTests(TestCase):
    """El enlace al mapa es lo único que el paciente no escribe a mano."""

    def crear(self, **cambios):
        datos = {
            "registro": "999",
            "especialidad": "GENERAL",
            "centro": "Clínica Viña",
            "comuna": "Viña del Mar",
        }
        datos.update(cambios)
        return Profesional(
            usuario=Usuario(first_name="Luz", last_name="Soto"),
            **datos,
        )

    def test_la_ubicacion_va_de_lo_preciso_a_lo_general(self):
        profesional = self.crear(direccion="Av. Libertad 1348")
        self.assertEqual(
            profesional.ubicacion,
            "Av. Libertad 1348, Clínica Viña, Viña del Mar",
        )

    def test_sin_direccion_la_ubicacion_no_deja_comas_sueltas(self):
        self.assertEqual(self.crear().ubicacion, "Clínica Viña, Viña del Mar")

    def test_el_enlace_codifica_los_espacios_y_los_acentos(self):
        """Una dirección sin codificar rompe la URL y el mapa cae en otro lugar."""
        enlace = self.crear(direccion="Av. Libertad 1348").enlace_mapa
        self.assertTrue(enlace.startswith("https://www.google.com/maps/dir/?api=1&destination="))
        self.assertNotIn(" ", enlace)
        self.assertIn("Libertad+1348", enlace)
        self.assertIn("Vi%C3%B1a", enlace)

    def test_el_enlace_acota_la_busqueda_al_pais(self):
        """Hay comunas chilenas con el mismo nombre en otros países."""
        enlace = self.crear(direccion="Av. Libertad 1348").enlace_mapa
        self.assertTrue(enlace.endswith("%2C+Chile"))

    def test_sin_direccion_no_hay_enlace(self):
        """Buscar por el nombre del centro mandaba al paciente a otra parte.

        Con centro "salud" y comuna "valparaiso", Maps resolvía la Clínica
        RedSalud de Av. Brasil 2350 y trazaba 41 minutos de ruta hasta un
        lugar donde no atiende nadie. Sin forma de que el paciente lo note,
        no mostrar el botón es la única opción honesta.
        """
        self.assertEqual(self.crear().enlace_mapa, "")
        self.assertEqual(self.crear(centro="salud", comuna="valparaiso").enlace_mapa, "")

    def test_una_direccion_en_blanco_no_cuenta_como_direccion(self):
        self.assertEqual(self.crear(direccion="   ").enlace_mapa, "")
        self.assertFalse(self.crear(direccion="   ").tiene_direccion)


class MiConsultaTests(TestCase):
    def setUp(self):
        usuario = crear_paciente("pro@test.cl", rol=Usuario.Rol.PROFESIONAL)
        self.profesional = Profesional.objects.create(
            usuario=usuario,
            registro="555",
            especialidad="GENERAL",
            centro="Clínica Viña",
            comuna="Viña del Mar",
            verificado=True,
        )
        self.client.force_login(usuario)
        self.url = reverse("cuentas:mi_consulta")

    def test_el_profesional_guarda_donde_atiende(self):
        from unittest.mock import patch

        # Nunca se llama a Nominatim de verdad desde una prueba.
        with patch("cuentas.geocodificacion.coordenadas", return_value=None):
            respuesta = self.client.post(
                self.url,
                {
                    "especialidad": "GENERAL",
                    "centro": "Clínica Viña",
                    "comuna": "Viña del Mar",
                    "direccion": "Av. Libertad 1348",
                    "como_llegar": "Piso 3, oficina 302",
                },
            )
        self.assertRedirects(respuesta, reverse("cuentas:inicio"))
        self.profesional.refresh_from_db()
        self.assertEqual(self.profesional.direccion, "Av. Libertad 1348")
        self.assertTrue(self.profesional.tiene_direccion)

    def test_sin_direccion_el_panel_se_lo_recuerda(self):
        respuesta = self.client.get(reverse("cuentas:inicio"))
        self.assertContains(respuesta, "No has puesto la dirección")

    def test_con_direccion_el_panel_no_insiste(self):
        self.profesional.direccion = "Av. Libertad 1348"
        self.profesional.save()
        respuesta = self.client.get(reverse("cuentas:inicio"))
        self.assertNotContains(respuesta, "No has puesto la dirección")

    def test_el_paciente_no_entra_a_mi_consulta(self):
        self.client.force_login(crear_paciente("otra@test.cl"))
        respuesta = self.client.get(self.url)
        self.assertRedirects(respuesta, reverse("cuentas:inicio"))


class ComoLlegarEnLasPaginasTests(TestCase):
    """El botón aparece donde el paciente lo necesita, y solo si sirve."""

    def setUp(self):
        from agenda.models import Cita, Horario

        self.paciente = crear_paciente()
        pro = crear_paciente("pro@test.cl", rol=Usuario.Rol.PROFESIONAL)
        self.profesional = Profesional.objects.create(
            usuario=pro,
            registro="777",
            especialidad="GENERAL",
            centro="Clínica Viña",
            comuna="Viña del Mar",
            verificado=True,
        )
        inicio = timezone.now() + timedelta(days=3)
        horario = Horario.objects.create(
            profesional=self.profesional,
            inicio=inicio,
            fin=inicio + timedelta(minutes=30),
            estado=Horario.Estado.RESERVADO,
        )
        Cita.objects.create(
            paciente=self.paciente,
            horario=horario,
            estado=Cita.Estado.CONFIRMADA,
        )
        self.client.force_login(self.paciente)

    def test_con_direccion_el_panel_ofrece_la_ruta(self):
        self.profesional.direccion = "Av. Libertad 1348"
        self.profesional.save()
        respuesta = self.client.get(reverse("cuentas:inicio"))
        self.assertContains(respuesta, "Cómo llegar")
        self.assertContains(respuesta, "Av. Libertad 1348")
        self.assertContains(respuesta, "google.com/maps/dir/")

    def test_sin_direccion_el_panel_avisa_en_vez_de_mandar_a_ciegas(self):
        respuesta = self.client.get(reverse("cuentas:inicio"))
        self.assertNotContains(respuesta, "google.com/maps/dir/")
        self.assertContains(respuesta, "todavía no publicó la dirección")

    def test_el_enlace_se_abre_aparte_y_sin_filtrar_la_sesion(self):
        """rel=noopener evita que la pestaña de Maps toque la nuestra."""
        self.profesional.direccion = "Av. Libertad 1348"
        self.profesional.save()
        respuesta = self.client.get(reverse("cuentas:inicio"))
        self.assertContains(respuesta, 'rel="noopener noreferrer"')


def _imagen_de_prueba(ancho=900, alto=600, formato="JPEG", con_gps=True):
    """Un JPEG real, apaisado y con coordenadas GPS en el EXIF."""
    import io as _io

    from PIL import Image

    imagen = Image.new("RGB", (ancho, alto), (120, 160, 200))
    datos = _io.BytesIO()
    if con_gps and formato == "JPEG":
        exif = Image.Exif()
        # 34853 es el bloque GPS: latitud y longitud de donde se tomó la foto.
        exif[34853] = {1: "S", 2: (33.0, 2.0, 46.0), 3: "W", 4: (71.0, 36.0, 32.0)}
        imagen.save(datos, format=formato, exif=exif)
    else:
        imagen.save(datos, format=formato)
    return datos.getvalue()


class RetratoTests(TestCase):
    """El procesado de la foto de perfil."""

    def test_la_foto_queda_cuadrada_y_del_tamano_acordado(self):
        import io as _io

        from PIL import Image

        from .retratos import LADO, procesar

        with Image.open(_io.BytesIO(procesar(_imagen_de_prueba()))) as salida:
            self.assertEqual(salida.size, (LADO, LADO))
            self.assertEqual(salida.format, "JPEG")

    def test_se_borra_el_exif_con_las_coordenadas_gps(self):
        """Una foto de teléfono trae dónde se tomó; eso no viaja al paciente."""
        import io as _io

        from PIL import Image

        from .retratos import procesar

        original = _imagen_de_prueba(con_gps=True)
        with Image.open(_io.BytesIO(original)) as antes:
            self.assertIn(34853, antes.getexif(), "la foto de prueba debía traer GPS")

        with Image.open(_io.BytesIO(procesar(original))) as despues:
            self.assertNotIn(34853, despues.getexif())

    def test_un_archivo_que_no_es_imagen_se_rechaza(self):
        from .retratos import RetratoInvalido, procesar

        with self.assertRaises(RetratoInvalido):
            procesar(b"esto es un txt con otro nombre")

    def test_una_imagen_enorme_se_rechaza_por_peso(self):
        from .retratos import TAMANO_MAXIMO, RetratoInvalido, procesar

        with self.assertRaises(RetratoInvalido) as caja:
            procesar(b"x" * (TAMANO_MAXIMO + 1))
        self.assertIn("8 MB", str(caja.exception))

    def test_acepta_png_y_lo_convierte_a_jpeg(self):
        import io as _io

        from PIL import Image

        from .retratos import procesar

        png = _imagen_de_prueba(formato="PNG", con_gps=False)
        with Image.open(_io.BytesIO(procesar(png))) as salida:
            self.assertEqual(salida.format, "JPEG")


class GeocodificacionTests(TestCase):
    """Nunca se llama a Nominatim de verdad: se simula la respuesta."""

    def test_devuelve_las_coordenadas_de_la_respuesta(self):
        from unittest.mock import patch

        from . import geocodificacion

        respuesta = b'[{"lat": "-33.0449", "lon": "-71.6057"}]'
        with patch.object(geocodificacion.urllib.request, "urlopen") as llamada:
            llamada.return_value.__enter__.return_value.read.return_value = respuesta
            self.assertEqual(
                geocodificacion.coordenadas("Av. Brasil 2950, Valparaíso"),
                (-33.0449, -71.6057),
            )

    def test_si_no_encuentra_la_direccion_devuelve_none(self):
        from unittest.mock import patch

        from . import geocodificacion

        with patch.object(geocodificacion.urllib.request, "urlopen") as llamada:
            llamada.return_value.__enter__.return_value.read.return_value = b"[]"
            self.assertIsNone(geocodificacion.coordenadas("Calle Que No Existe 1"))

    def test_si_el_servicio_falla_devuelve_none_y_no_revienta(self):
        """Que OSM esté caído no puede tumbar el guardado del profesional."""
        from unittest.mock import patch

        from . import geocodificacion

        with patch.object(
            geocodificacion.urllib.request, "urlopen", side_effect=TimeoutError
        ):
            self.assertIsNone(geocodificacion.coordenadas("Av. Brasil 2950"))

    def test_una_direccion_vacia_no_gasta_una_consulta(self):
        from unittest.mock import patch

        from . import geocodificacion

        with patch.object(geocodificacion.urllib.request, "urlopen") as llamada:
            self.assertIsNone(geocodificacion.coordenadas("   "))
            llamada.assert_not_called()


class MapaDelProfesionalTests(TestCase):
    def crear(self, **cambios):
        datos = {
            "registro": "321",
            "especialidad": "GENERAL",
            "centro": "Clínica Viña",
            "comuna": "Viña del Mar",
            "direccion": "Av. Libertad 1348",
        }
        datos.update(cambios)
        return Profesional(usuario=Usuario(first_name="Luz", last_name="Soto"), **datos)

    def test_sin_coordenadas_no_hay_mapa(self):
        self.assertEqual(self.crear().enlace_mapa_incrustado, "")

    def test_con_coordenadas_el_mapa_apunta_a_openstreetmap(self):
        pro = self.crear(latitud=-33.0449, longitud=-71.6057)
        enlace = pro.enlace_mapa_incrustado
        self.assertIn("openstreetmap.org/export/embed.html", enlace)
        self.assertIn("marker=-33.0449%2C-71.6057", enlace)
        self.assertIn("bbox=", enlace)

    def test_con_coordenadas_la_ruta_usa_el_punto_exacto(self):
        """Lo que elimina que Maps interprete mal el texto de la dirección."""
        pro = self.crear(latitud=-33.0449, longitud=-71.6057)
        self.assertIn("destination=-33.0449%2C-71.6057", pro.enlace_mapa)

    def test_sin_coordenadas_la_ruta_cae_al_texto(self):
        self.assertIn("Libertad", self.crear().enlace_mapa)

    def test_las_iniciales_salen_del_nombre(self):
        """Viven en Usuario, no en Profesional: el paciente también tiene cara."""
        self.assertEqual(self.crear().usuario.iniciales, "LS")
        self.assertEqual(Usuario(first_name="ana", last_name="pérez").iniciales, "AP")
        # Una cuenta a medio llenar no debe romper el círculo del retrato.
        self.assertEqual(Usuario(first_name="Ana", last_name="").iniciales, "A")
        self.assertEqual(Usuario(first_name="", last_name="").iniciales, "")


class SubirRetratoTests(TestCase):
    """El recorrido completo: el profesional sube la foto y el paciente la ve."""

    def setUp(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        self.SimpleUploadedFile = SimpleUploadedFile
        usuario = crear_paciente("pro@test.cl", rol=Usuario.Rol.PROFESIONAL)
        self.profesional = Profesional.objects.create(
            usuario=usuario,
            registro="888",
            especialidad="GENERAL",
            centro="Clínica Viña",
            comuna="Viña del Mar",
            verificado=True,
        )
        self.client.force_login(usuario)
        self.url = reverse("cuentas:mi_consulta")

    def tearDown(self):
        from .retratos import eliminar

        self.profesional.usuario.refresh_from_db()
        eliminar(self.profesional.usuario.retrato)

    def datos(self, **cambios):
        base = {
            "especialidad": "GENERAL",
            "centro": "Clínica Viña",
            "region": "VALPARAISO",
            "comuna": "Viña del Mar",
            "direccion": "",
            "como_llegar": "",
        }
        base.update(cambios)
        return base

    def archivo(self, nombre="foto.jpg", tipo="image/jpeg"):
        return self.SimpleUploadedFile(nombre, _imagen_de_prueba(), content_type=tipo)

    def test_la_foto_se_guarda_y_el_profesional_queda_con_retrato(self):
        respuesta = self.client.post(self.url, self.datos(foto=self.archivo()))
        self.assertRedirects(respuesta, reverse("cuentas:inicio"))
        self.profesional.usuario.refresh_from_db()
        self.assertTrue(self.profesional.usuario.retrato.startswith("retratos/"))

    def test_un_archivo_que_no_es_imagen_no_se_guarda(self):
        falsa = self.SimpleUploadedFile(
            "virus.jpg", b"no soy una imagen", content_type="image/jpeg"
        )
        respuesta = self.client.post(self.url, self.datos(foto=falsa))
        self.assertContains(respuesta, "no es una imagen válida")
        self.profesional.usuario.refresh_from_db()
        self.assertEqual(self.profesional.usuario.retrato, "")

    def test_el_paciente_puede_ver_la_foto(self):
        self.client.post(self.url, self.datos(foto=self.archivo()))
        self.client.force_login(crear_paciente("pac@test.cl"))
        respuesta = self.client.get(
            reverse("cuentas:retrato", args=[self.profesional.usuario.pk])
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta["Content-Type"], "image/jpeg")

    def test_la_foto_del_profesional_si_se_cachea(self):
        """Al revés que las fotos de evaluación, que van con no-store."""
        # private: la cachea el navegador del paciente, no un proxy compartido.
        self.client.post(self.url, self.datos(foto=self.archivo()))
        self.client.force_login(crear_paciente("pac2@test.cl"))
        respuesta = self.client.get(
            reverse("cuentas:retrato", args=[self.profesional.usuario.pk])
        )
        self.assertIn("max-age", respuesta["Cache-Control"])

    def test_sin_sesion_no_se_ve_la_foto(self):
        self.client.post(self.url, self.datos(foto=self.archivo()))
        self.client.logout()
        respuesta = self.client.get(
            reverse("cuentas:retrato", args=[self.profesional.usuario.pk])
        )
        self.assertEqual(respuesta.status_code, 302)

    def test_un_profesional_sin_verificar_no_expone_su_foto(self):
        """No está en el directorio, así que su cara tampoco es pública."""
        self.client.post(self.url, self.datos(foto=self.archivo()))
        self.profesional.verificado = False
        self.profesional.save()
        self.client.force_login(crear_paciente("pac3@test.cl"))
        respuesta = self.client.get(
            reverse("cuentas:retrato", args=[self.profesional.usuario.pk])
        )
        self.assertEqual(respuesta.status_code, 404)

    def test_quitar_la_foto_la_borra(self):
        self.client.post(self.url, self.datos(foto=self.archivo()))
        self.client.post(self.url, self.datos(quitar_foto="on"))
        self.profesional.usuario.refresh_from_db()
        self.assertEqual(self.profesional.usuario.retrato, "")

    def test_subir_y_quitar_a_la_vez_es_ambiguo(self):
        respuesta = self.client.post(
            self.url, self.datos(foto=self.archivo(), quitar_foto="on")
        )
        self.assertContains(respuesta, "no las dos cosas")

    def test_guardar_la_direccion_pide_las_coordenadas_una_sola_vez(self):
        from unittest.mock import patch

        with patch("cuentas.geocodificacion.coordenadas", return_value=(-33.0, -71.6)) as geo:
            self.client.post(self.url, self.datos(direccion="Av. Libertad 1348"))
            self.assertEqual(geo.call_count, 1)
            # Guardar de nuevo sin cambiar el lugar no vuelve a consultar.
            self.client.post(self.url, self.datos(direccion="Av. Libertad 1348"))
            self.assertEqual(geo.call_count, 1)

        self.profesional.refresh_from_db()
        self.assertEqual(self.profesional.latitud, -33.0)

    def test_si_el_geocodificador_falla_los_datos_igual_se_guardan(self):
        """Perder el mapa es molesto; perder lo que escribió el profesional, no."""
        from unittest.mock import patch

        with patch("cuentas.geocodificacion.coordenadas", return_value=None):
            respuesta = self.client.post(
                self.url, self.datos(direccion="Calle Inventada 999"), follow=True
            )

        self.profesional.refresh_from_db()
        self.assertEqual(self.profesional.direccion, "Calle Inventada 999")
        self.assertIsNone(self.profesional.latitud)
        self.assertContains(respuesta, "no pudimos ubicar esa dirección")


class PaginasDeErrorTests(TestCase):
    """Un 403 no puede ser un callejón sin salida."""

    def test_el_profesional_que_cae_en_una_pagina_de_paciente_entiende_por_que(self):
        """El caso real: cambió de cuenta y volvió con el botón «atrás»."""
        usuario = crear_paciente("pro@test.cl", rol=Usuario.Rol.PROFESIONAL)
        Profesional.objects.create(
            usuario=usuario, registro="404", especialidad="GENERAL",
            centro="Centro", comuna="Valparaíso", verificado=True,
        )
        self.client.force_login(usuario)
        respuesta = self.client.get(reverse("agenda:directorio"))
        self.assertEqual(respuesta.status_code, 403)
        self.assertContains(
            respuesta, "esta página es de los pacientes", status_code=403
        )
        self.assertContains(respuesta, "Ir a mi inicio", status_code=403)

    def test_el_paciente_que_cae_en_una_pagina_de_profesional_tambien(self):
        self.client.force_login(crear_paciente("pac@test.cl"))
        respuesta = self.client.get(reverse("agenda:mis_horarios"))
        self.assertEqual(respuesta.status_code, 403)
        self.assertContains(
            respuesta, "esta página es de los profesionales", status_code=403
        )

    def test_la_pagina_de_error_no_revienta_sin_sesion(self):
        """Si 403.html fallara al renderizar, el usuario vería un 500."""
        from django.template.loader import get_template

        for plantilla in ("403.html", "404.html"):
            html = get_template(plantilla).render(
                {"user": None, "avisos_sin_leer": 0, "avisos_recientes": []}
            )
            self.assertIn("Ir a mi inicio", html, plantilla)


class AlmacenamientoTests(TestCase):
    """El backend que decide entre el disco y Supabase.

    Ninguna de estas pruebas toca Supabase: la configuración lo apaga
    cuando corre la suite, y eso mismo se comprueba acá, porque olvidarlo
    significaría borrar fotos de pacientes reales.
    """

    def setUp(self):
        import shutil
        import tempfile

        from django.test import override_settings

        self.carpeta = tempfile.mkdtemp()
        ajustes = override_settings(ALMACENAMIENTO_PRIVADO=self.carpeta)
        ajustes.enable()
        self.addCleanup(ajustes.disable)
        self.addCleanup(shutil.rmtree, self.carpeta, ignore_errors=True)

    def test_la_suite_nunca_escribe_en_supabase(self):
        """La red de seguridad: si esto falla, las pruebas tocan el bucket real."""
        from django.conf import settings

        from config.almacenamiento import donde_guarda

        self.assertEqual(settings.SUPABASE_SERVICE_KEY, "")
        self.assertEqual(donde_guarda(), "disco local")

    def test_guarda_lee_y_borra_en_el_disco(self):
        from config.almacenamiento import eliminar, guardar, leer

        ruta = guardar("retratos/9/x.jpg", b"unos bytes", "image/jpeg")
        self.assertEqual(leer(ruta), b"unos bytes")
        eliminar(ruta)
        with self.assertRaises(FileNotFoundError):
            leer(ruta)

    def test_borrar_lo_que_ya_no_esta_no_es_un_error(self):
        """El objetivo era que no estuviera, y no está."""
        from config.almacenamiento import eliminar

        eliminar("retratos/9/no-existe.jpg")
        eliminar("")

    def test_leer_algo_inexistente_levanta_el_error_que_las_vistas_esperan(self):
        """Las vistas traducen FileNotFoundError a un 404."""
        from config.almacenamiento import leer

        with self.assertRaises(FileNotFoundError):
            leer("retratos/9/jamas.jpg")

    def test_elige_supabase_solo_si_estan_las_dos_credenciales(self):
        from django.test import override_settings

        from config.almacenamiento import donde_guarda

        casos = [
            ("", "", "disco local"),
            ("https://x.supabase.co", "", "disco local"),
            ("", "clave", "disco local"),
            ("https://x.supabase.co", "clave", "Supabase Storage"),
        ]
        for url, clave, esperado in casos:
            with override_settings(SUPABASE_URL=url, SUPABASE_SERVICE_KEY=clave):
                self.assertEqual(donde_guarda(), esperado, f"{url!r} {clave!r}")

    def test_la_ruta_conserva_las_carpetas_en_la_url(self):
        """Si las barras se escaparan, Supabase vería un nombre con %2F."""
        from django.test import override_settings

        from config import almacenamiento

        with override_settings(
            SUPABASE_URL="https://x.supabase.co", SUPABASE_BUCKET="balde"
        ):
            url = almacenamiento._url("retratos/9/ab cd.jpg")
        self.assertIn("/storage/v1/object/balde/retratos/9/", url)
        self.assertIn("ab%20cd.jpg", url)
