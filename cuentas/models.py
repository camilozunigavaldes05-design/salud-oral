from decimal import Decimal
from urllib.parse import urlencode

from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class UsuarioManager(BaseUserManager):
    use_in_migrations = True

    def _crear_usuario(self, email, password, **extra):
        if not email:
            raise ValueError("El correo es obligatorio")
        usuario = self.model(email=self.normalize_email(email), **extra)
        usuario.set_password(password)
        usuario.save(using=self._db)
        return usuario

    def create_user(self, email, password=None, **extra):
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._crear_usuario(email, password, **extra)

    def create_superuser(self, email, password=None, **extra):
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        extra.setdefault("rol", Usuario.Rol.ADMINISTRADOR)
        return self._crear_usuario(email, password, **extra)


class Usuario(AbstractUser):
    class Rol(models.TextChoices):
        PACIENTE = "PACIENTE", "Paciente"
        PROFESIONAL = "PROFESIONAL", "Profesional"
        ADMINISTRADOR = "ADMINISTRADOR", "Administrador"

    class Estado(models.TextChoices):
        ACTIVA = "ACTIVA", "Activa"
        PENDIENTE_VERIFICACION = "PENDIENTE_VERIFICACION", "Pendiente de verificación"
        SUSPENDIDA = "SUSPENDIDA", "Suspendida"
        BLOQUEADA = "BLOQUEADA", "Bloqueada"

    username = None
    email = models.EmailField("correo", max_length=120, unique=True)
    first_name = models.CharField("nombre", max_length=80)
    last_name = models.CharField("apellido", max_length=80)
    rol = models.CharField(max_length=20, choices=Rol.choices, default=Rol.PACIENTE)
    estado = models.CharField(max_length=25, choices=Estado.choices, default=Estado.ACTIVA)
    intentos_fallidos = models.PositiveIntegerField(default=0)
    bloqueado_hasta = models.DateTimeField(null=True, blank=True)
    # Ruta dentro de almacenamiento_privado; la sirve una vista, no /static/.
    # Va en Usuario y no en Profesional porque los dos roles tienen cara: el
    # paciente quiere ver con quien se atiende, y el profesional quiere
    # reconocer a quien entra por la puerta. Quien puede ver cual lo decide
    # la vista, que no es lo mismo para los dos.
    retrato = models.CharField(max_length=255, blank=True, default="")

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["first_name", "last_name"]

    objects = UsuarioManager()

    class Meta:
        db_table = "usuario"

    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.email})"

    @property
    def iniciales(self):
        """Para el circulo cuando no hay foto."""
        return f"{(self.first_name or ' ')[:1]}{(self.last_name or ' ')[:1]}".upper().strip()

    @property
    def nombre_completo(self):
        return f"{self.first_name} {self.last_name}".strip()


class FichaClinica(models.Model):
    """Datos que el paciente declara y que el profesional necesita leer.

    Es declaracion del propio paciente, no medicion clinica.
    Todo es opcional: nadie queda bloqueado por no completarla.
    """

    paciente = models.OneToOneField(
        Usuario,
        on_delete=models.CASCADE,
        primary_key=True,
        related_name="ficha",
        limit_choices_to={"rol": "PACIENTE"},
    )
    estatura_cm = models.PositiveSmallIntegerField(
        "estatura (cm)",
        null=True,
        blank=True,
        validators=[MinValueValidator(50), MaxValueValidator(250)],
    )
    peso_kg = models.DecimalField(
        "peso (kg)",
        max_digits=5,
        decimal_places=1,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("2.0")), MaxValueValidator(Decimal("400.0"))],
    )
    molestias = models.TextField(
        "molestias o síntomas",
        blank=True,
        default="",
        max_length=1000,
    )
    desde_cuando = models.CharField(
        "desde cuándo",
        max_length=80,
        blank=True,
        default="",
    )
    actualizada_en = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "ficha_clinica"
        verbose_name = "ficha clínica"
        verbose_name_plural = "fichas clínicas"

    def __str__(self):
        return f"Ficha de {self.paciente}"

    @property
    def tiene_datos(self):
        return any([self.estatura_cm, self.peso_kg, self.molestias.strip()])


# El paciente no escribe la direccion a mano: la app arma el enlace.
# Google Maps resuelve la ruta desde donde este el telefono, asi que el
# esquema de URLs basta y no hace falta clave, mapa incrustado ni permiso
# de ubicacion del navegador.
MAPAS = "https://www.google.com/maps/dir/"

# Las comunas chilenas se repiten en otros paises; el pais acota la busqueda.
PAIS = "Chile"


def normalizar_comuna(valor):
    """Espacios colapsados y Capital Inicial.

    Vive suelta y no dentro de `Profesional.save` porque quien compara si
    la comuna cambio necesita normalizar igual antes de comparar. Cuando
    no era asi, el guardado normalizaba despues de la comparacion, el lugar
    parecia distinto cada vez y se geocodificaba en cada guardado.
    """
    return " ".join((valor or "").split()).title()


class Region(models.TextChoices):
    """Las 16 regiones de Chile, de norte a sur, que es como se listan aca.

    La comuna sigue siendo texto libre porque son 346 y cambian; la region
    es corta y estable, y es lo que el paciente usa para acotar la busqueda
    antes de mirar comunas.
    """

    ARICA = "ARICA", "Arica y Parinacota"
    TARAPACA = "TARAPACA", "Tarapacá"
    ANTOFAGASTA = "ANTOFAGASTA", "Antofagasta"
    ATACAMA = "ATACAMA", "Atacama"
    COQUIMBO = "COQUIMBO", "Coquimbo"
    VALPARAISO = "VALPARAISO", "Valparaíso"
    METROPOLITANA = "METROPOLITANA", "Metropolitana de Santiago"
    OHIGGINS = "OHIGGINS", "Libertador General Bernardo O'Higgins"
    MAULE = "MAULE", "Maule"
    NUBLE = "NUBLE", "Ñuble"
    BIOBIO = "BIOBIO", "Biobío"
    ARAUCANIA = "ARAUCANIA", "La Araucanía"
    RIOS = "RIOS", "Los Ríos"
    LAGOS = "LAGOS", "Los Lagos"
    AYSEN = "AYSEN", "Aysén del General Carlos Ibáñez del Campo"
    MAGALLANES = "MAGALLANES", "Magallanes y de la Antártica Chilena"


class Especialidad(models.TextChoices):
    """Especialidades odontologicas, como las reconoce el registro chileno.

    Era texto libre y quedo inservible para filtrar: en la base hay
    "doctor" y "Odontologia" escritos a mano. Con opciones cerradas el
    paciente puede elegir por lo que necesita en vez de adivinar como lo
    escribio cada profesional.
    """

    GENERAL = "GENERAL", "Odontología general"
    CIRUGIA = "CIRUGIA", "Cirugía y traumatología buco-maxilofacial"
    ENDODONCIA = "ENDODONCIA", "Endodoncia"
    IMAGENOLOGIA = "IMAGENOLOGIA", "Imagenología oral y maxilofacial"
    IMPLANTOLOGIA = "IMPLANTOLOGIA", "Implantología buco-maxilofacial"
    ODONTOPEDIATRIA = "ODONTOPEDIATRIA", "Odontopediatría"
    ORTODONCIA = "ORTODONCIA", "Ortodoncia y ortopedia dentomaxilar"
    PATOLOGIA = "PATOLOGIA", "Patología oral"
    PERIODONCIA = "PERIODONCIA", "Periodoncia"
    REHABILITACION = "REHABILITACION", "Rehabilitación oral"
    TRASTORNOS = "TRASTORNOS", "Trastornos temporomandibulares y dolor orofacial"


class Profesional(models.Model):
    usuario = models.OneToOneField(
        Usuario,
        on_delete=models.CASCADE,
        primary_key=True,
        related_name="profesional",
    )
    registro = models.CharField(max_length=20, unique=True)
    especialidad = models.CharField(
        max_length=20,
        choices=Especialidad.choices,
        default=Especialidad.GENERAL,
    )
    centro = models.CharField(max_length=120)
    region = models.CharField(
        "región",
        max_length=20,
        choices=Region.choices,
        blank=True,
        default="",
    )
    comuna = models.CharField(max_length=60)
    direccion = models.CharField(
        "dirección",
        max_length=160,
        blank=True,
        default="",
    )
    como_llegar = models.CharField(
        "cómo llegar",
        max_length=200,
        blank=True,
        default="",
    )
    # Las pone el geocodificador al guardar la direccion. Si quedan en None
    # es que no se pudo ubicar: no hay mapa y el enlace cae al texto.
    latitud = models.FloatField(null=True, blank=True)
    longitud = models.FloatField(null=True, blank=True)
    verificado = models.BooleanField(default=False)

    class Meta:
        db_table = "profesional"
        verbose_name_plural = "profesionales"

    def save(self, *args, **kwargs):
        """Normaliza la comuna: el filtro la agrupa por texto exacto.

        Sin esto "valparaiso", "Valparaiso" y " Valparaíso " son tres
        comunas distintas en el desplegable, y ninguna encuentra a las otras.
        """
        self.comuna = normalizar_comuna(self.comuna)
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.usuario} - {self.get_especialidad_display()}"

    @property
    def ubicacion(self):
        """Donde atiende, en una linea, de lo preciso a lo general."""
        partes = [self.direccion, self.centro, self.comuna]
        return ", ".join(parte.strip() for parte in partes if parte.strip())

    @property
    def tiene_direccion(self):
        return bool(self.direccion.strip())

    @property
    def esta_ubicado(self):
        """Tiene coordenadas, o sea se puede dibujar su mapa."""
        return self.latitud is not None and self.longitud is not None

    @property
    def enlace_mapa(self):
        """Indicaciones hacia la consulta, o cadena vacia si no hay a donde.

        Con coordenadas apunta al punto exacto. Sin ellas usa el texto de
        la direccion, que Maps resuelve bien cuando hay calle y numero.

        Exige la direccion a proposito. Sin ella probamos a buscar por el
        nombre del centro y Maps devolvia un lugar equivocado con toda
        confianza: con centro "salud" y comuna "valparaiso" aterrizaba en
        la Clinica RedSalud de Av. Brasil 2350, a 41 minutos, que no es
        donde atiende nadie de aqui. Mandar al paciente a la direccion
        errada es peor que no darle el boton, porque no tiene como saberlo.
        """
        if self.esta_ubicado:
            destino = f"{self.latitud},{self.longitud}"
        elif self.tiene_direccion:
            destino = f"{self.ubicacion}, {PAIS}"
        else:
            return ""
        return f"{MAPAS}?{urlencode({'api': '1', 'destination': destino})}"

    @property
    def enlace_mapa_incrustado(self):
        """Mapa de OpenStreetMap centrado en la consulta, para un <iframe>.

        OSM no pide clave ni facturacion, al reves que el Embed API de
        Google. El recuadro son ~400 m de lado: se ve la manzana y las
        calles de alrededor, que es lo que sirve para orientarse.
        """
        if not self.esta_ubicado:
            return ""
        margen = 0.004
        caja = ",".join(str(round(valor, 5)) for valor in (
            self.longitud - margen, self.latitud - margen,
            self.longitud + margen, self.latitud + margen,
        ))
        parametros = urlencode({
            "bbox": caja,
            "layer": "mapnik",
            "marker": f"{self.latitud},{self.longitud}",
        })
        return f"https://www.openstreetmap.org/export/embed.html?{parametros}"

