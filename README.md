# Sistema web de monitoreo y evaluación de riesgo de salud oral

Proyecto del ramo **Ingeniería de Software (CINF1063)** — Universidad Viña del Mar.

**Equipo:** Diego Herraz · Javier Roa · Camilo Zuñiga · Nicolas Ivani
**Docente:** Pablo Ormeño Arriagada

Página web responsiva que permite al paciente fotografiar su cavidad bucal, validar la calidad de la imagen, obtener una clasificación orientativa del riesgo (Bajo, Moderado o Alto) mediante IA y solicitar una cita con un profesional de la salud oral.

---

## Índice

1. [Tecnologías](#1-tecnologías)
2. [Estructura del proyecto](#2-estructura-del-proyecto)
3. [Primera vez: cómo instalar el proyecto en tu PC](#3-primera-vez-cómo-instalar-el-proyecto-en-tu-pc)
4. [Cómo trabajar día a día](#4-cómo-trabajar-día-a-día)
5. [Trabajo con ramas y Pull Requests](#5-trabajo-con-ramas-y-pull-requests)
6. [Base de datos y migraciones](#6-base-de-datos-y-migraciones)
7. [Versiones del proyecto](#7-versiones-del-proyecto)
8. [Reglas del equipo](#8-reglas-del-equipo)
9. [Problemas frecuentes](#9-problemas-frecuentes)

---

## 1. Tecnologías

| Parte | Tecnología |
|---|---|
| Lenguaje | Python 3.13 |
| Framework web | Django (con plantillas HTML) |
| Base de datos | PostgreSQL alojado en **Supabase** |
| Almacenamiento de imágenes | Carpeta privada `almacenamiento_privado/` en cada PC (más adelante, Supabase Storage) |
| Filtro de calidad de imagen | OpenCV (luminancia y varianza del Laplaciano) |
| Clasificación de riesgo | PyTorch, con el modelo EfficientNet-B0 entrenado en el repositorio `SaludOral-IA` |
| Control de versiones | Git + GitHub |

---

## 2. Estructura del proyecto

Cada app de Django corresponde a un componente del informe (Tabla 6-2):

| Carpeta | Qué contiene | Requerimientos |
|---|---|---|
| `config/` | Configuración general del proyecto (`settings.py`, `urls.py`) | — |
| `cuentas/` | Usuarios, roles, registro e inicio de sesión | RF-01 |
| `evaluaciones/` | Consentimiento, carga de imagen, validación de calidad, IA, reporte e historial | RF-02 a RF-05 |
| `agenda/` | Horarios, bloqueo temporal de 15 minutos y citas | RF-06, RF-08, RF-09 |
| `notificaciones/` | Correos y alertas internas sobre las citas | RF-07 |
| `administracion/` | Verificación de profesionales, perfiles y auditoría | RF-10 |
| `ia/` | Modelo de IA entrenado (`ia/modelos/best_efficientnet_b0.pt`) y el código que lo usa | RF-04 |
| `templates/` | Molde general de todas las páginas (`base.html`) | — |

Archivos importantes en la raíz:

| Archivo | Para qué sirve | ¿Se sube a GitHub? |
|---|---|---|
| `manage.py` | Ejecuta los comandos de Django | Sí |
| `requirements.txt` | Lista de paquetes que hay que instalar | Sí |
| `.gitignore` | Indica qué archivos **no** se suben | Sí |
| `.env` | Contraseñas y claves (base de datos, Django) | **No, nunca** |
| `venv/` | Entorno virtual de cada persona | **No** |
| `almacenamiento_privado/` | Fotografías que suben los pacientes en tu PC | **No, nunca** |

---

## 3. Primera vez: cómo instalar el proyecto en tu PC

Esto se hace **una sola vez** por computador.

### Paso 1. Aceptar la invitación

Revisa tu correo o la campana de notificaciones en github.com y acepta la invitación al repositorio `salud-oral`.

### Paso 2. Instalar los programas necesarios

| Programa | Dónde | Importante |
|---|---|---|
| Python 3.13 | python.org | En el instalador, **marca "Add Python to PATH"** |
| Git | git-scm.com, o en una terminal: `winget install --id Git.Git -e` | Opciones por defecto |
| VS Code | code.visualstudio.com | Opciones por defecto |

Después de instalar, **cierra y vuelve a abrir** VS Code.

Para comprobar que están instalados, en una terminal:

```bash
python --version
git --version
```

### Paso 3. Configurar Git con tus datos

Usa el **mismo correo de tu cuenta de GitHub**, para que tus cambios aparezcan con tu nombre:

```bash
git config --global user.name "Tu Nombre"
git config --global user.email "correo_de_tu_github@gmail.com"
```

### Paso 4. Descargar el proyecto

1. Crea o elige una carpeta, por ejemplo `Documentos/Ing.Soft`.
2. Ábrela en VS Code: **Archivo → Abrir carpeta**.
3. Abre la terminal: **Terminal → Nueva terminal**.
4. Ejecuta:

```bash
git clone https://github.com/camilozunigavaldes05-design/salud-oral.git
```

5. Abre en VS Code la carpeta `salud-oral` que se acaba de crear (**Archivo → Abrir carpeta**) y abre de nuevo la terminal.

6. **Cámbiate a la rama con el trabajo más reciente.** Al clonar quedas en
   `main`, que solo tiene lo que ya pasó por Pull Request. Lo último está en
   la rama de trabajo:

```bash
git checkout feature/rediseno-frontend
```

> Mira primero si esa rama ya se unió a `main` (ver
> [Trabajo con ramas](#5-trabajo-con-ramas-y-pull-requests)). Si ya está unida,
> `main` basta y este paso sobra.

### Paso 5. Crear el entorno virtual e instalar los paquetes

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

Sabrás que el entorno está activo porque aparece `(venv)` al inicio de la línea de la terminal.

> Si al activar aparece un error rojo sobre "ejecución de scripts deshabilitada", ejecuta una vez:
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, responde **S** y vuelve a activar.
>
> En Mac o Linux, el comando para activar es `source venv/bin/activate`.

### Paso 6. Crear el archivo `.env`

1. En VS Code, crea un archivo llamado exactamente `.env` en la raíz del proyecto, **al lado de `manage.py`**.
2. Pega el contenido que te enviará Camilo **por mensaje privado**. Tiene esta forma:

```
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1
SECRET_KEY='...'

DB_NAME=postgres
DB_USER=...
DB_PASSWORD=...
DB_HOST=...
DB_PORT=5432

EMAIL_USER=...
EMAIL_PASSWORD=...

SUPABASE_URL=https://qzbnqhnbmicqxalwtuqe.supabase.co
SUPABASE_SERVICE_KEY=
SUPABASE_BUCKET=salud-oral
```

3. Guarda con `Ctrl + S`.

> **Guarda el archivo en UTF-8.** Si lo creas desde PowerShell con `>` o
> `Set-Content` sin `-Encoding utf8`, queda en UTF-16 y la aplicación no
> lee **ninguna** variable, sin decir por qué. Lo más seguro es crearlo
> desde VS Code.

> `EMAIL_USER` y `EMAIL_PASSWORD` son la cuenta de Gmail del proyecto y su **contraseña de aplicación** (16 letras, sin espacios). Si no las tienes, la aplicación funciona igual: los correos no se envían, sino que se muestran en la terminal donde corre `runserver`.

> `SUPABASE_SERVICE_KEY` puede quedar **vacía** para trabajar en tu
> computador: las fotos se guardan en la carpeta `almacenamiento_privado/`.
> Solo hace falta al publicar, porque allá el disco se borra en cada
> despliegue. Si la pones, las fotos van a Supabase y cada carga tarda
> un segundo más desde Chile, que es normal.

> Para probar desde el **celular**, agrega la IP de tu computador a
> `ALLOWED_HOSTS` (por ejemplo `192.168.1.82`) y levanta el servidor con
> `python manage.py runserver 0.0.0.0:8000`. Tienen que estar en el mismo WiFi.

> **Nunca subas este archivo a GitHub ni lo compartas en grupos.** El `.gitignore` ya lo protege, pero no lo copies a otras carpetas ni lo pegues en otros lados.

### Paso 7. Probar que todo funciona

```bash
python manage.py showmigrations
```

Si aparece una lista de apps con `[ ]` o `[X]`, estás conectado a la base de datos del equipo. Si aparece un error, revisa la sección [Problemas frecuentes](#9-problemas-frecuentes).

### Paso 8. Crear tu cuenta de administrador (opcional)

Para entrar al panel `http://127.0.0.1:8000/admin/` necesitas una cuenta propia:

```bash
python manage.py createsuperuser
```

> En este proyecto **se inicia sesión con el correo**, no con un nombre de usuario. El comando te pedirá correo, nombre, apellido y contraseña. Mientras escribes la contraseña no se ve nada en pantalla: es normal, escríbela y presiona Enter.

---

### Paso 9. Probar el modelo de IA (opcional)

El modelo viene en `ia/modelos/best_efficientnet_b0.pt` y se instala con `requirements.txt` (incluye PyTorch, que pesa varios cientos de MB). Para probarlo con una foto:

```bash
python -m ia.predict --image ruta\a\una\foto.jpg
```

Debe mostrar las probabilidades que entrega el modelo. La aplicación convierte esa probabilidad en un nivel de riesgo en `evaluaciones/riesgo.py`:

| Probabilidad que entrega el modelo | Nivel que ve el paciente |
|---|---|
| Menos de 30 % | Bajo |
| Entre 30 % y 50 % | Moderado |
| 50 % o más | Alto |

Si el equipo decide otros cortes, se cambian solo en `UMBRAL_MODERADO` y `UMBRAL_ALTO` de ese archivo.

---

## 4. Cómo trabajar día a día

### Al empezar a trabajar

1. Abre VS Code en la carpeta `salud-oral`.
2. Abre la terminal y activa el entorno:

```bash
venv\Scripts\activate
```

3. **Baja los cambios que subieron tus compañeros:**

```bash
git pull
```

4. Si alguien agregó paquetes nuevos, instálalos:

```bash
pip install -r requirements.txt
```

### Al terminar algo que funciona

```bash
git status
git add .
git commit -m "Agrega modelo Cita con sus estados"
git push
```

- `git status` muestra qué archivos cambiaste. **Revisa que no aparezca `.env`.**
- `git add .` prepara todos los cambios.
- `git commit -m "..."` guarda una versión con una descripción.
- `git push` la sube a GitHub para que el resto la vea.

### Ver la aplicación en el celular

La aplicación está pensada para el teléfono, y hay cosas que **solo** se pueden
probar ahí: que la cámara se abra al tocar «Tomar una foto», que los botones se
alcancen con el pulgar, que nada se salga de la pantalla.

El teléfono y el computador tienen que estar en **el mismo WiFi**.

**1. Averigua la IP de tu computador en la red.** En PowerShell:

```powershell
ipconfig
```

Busca la línea `Dirección IPv4` de tu adaptador WiFi. Es algo como
`192.168.1.82`. Ignora las que empiecen con `172.` : esas son de máquinas
virtuales y no sirven.

**2. Agrega esa IP al `.env`,** en la línea que ya existe:

```
ALLOWED_HOSTS=localhost,127.0.0.1,192.168.1.82
```

Sin esto Django muestra una página **DisallowedHost** que dice exactamente
qué IP falta agregar. Si la ves, es esto: copia la IP que te nombra, pégala
en la línea de arriba y **reinicia el servidor** (el `.env` se lee al
arrancar, no en cada petición).

**3. Levanta el servidor abierto a la red** (no solo a tu propio computador):

```bash
python manage.py runserver 0.0.0.0:8000
```

**4. En el teléfono**, abre el navegador y entra a tu IP con el puerto:

```
http://192.168.1.82:8000/
```

> **La primera vez Windows pregunta** si permites que Python acepte conexiones.
> Hay que decir que sí, o el teléfono no llega.

#### Si no carga

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| Página «DisallowedHost» | Falta la IP en `ALLOWED_HOSTS` | La propia página dice qué IP agregar. Pégala y **reinicia** el servidor |
| No carga nada, se queda esperando | El firewall bloquea el puerto, o el router aísla los dispositivos | Prueba con los datos móviles apagados; si sigue, el router tiene «aislamiento de clientes» activado |
| Carga pero sin estilos | Estás entrando a `127.0.0.1` desde el teléfono | Esa dirección es el propio teléfono. Usa la IP del computador |

> La cámara funciona por HTTP en la red local porque se abre con el atributo
> `capture` del formulario, no con JavaScript. Si algún día se cambia por
> acceso directo a la cámara, va a hacer falta HTTPS incluso en local.

### Cómo escribir buenos mensajes de commit

| Bien | Mal |
|---|---|
| `Agrega modelo Usuario con roles` | `cambios` |
| `Corrige validación de tamaño de imagen` | `arreglo` |
| `Crea plantilla de la pantalla P03` | `asdf` |

Empieza con un verbo (Agrega, Corrige, Crea, Actualiza, Elimina) y di **qué** cambió.

---

## 5. Trabajo con ramas y Pull Requests

Para no pisarnos el código, **nadie trabaja directo en `main`**. La rama `main` siempre debe tener una versión que funcione.

### Qué es una rama

Una rama es una copia del proyecto donde puedes hacer cambios sin afectar a los demás. Cuando terminas, pides que tus cambios se unan a `main` mediante un **Pull Request**.

### Flujo de trabajo

**1. Actualiza `main` antes de empezar algo nuevo:**

```bash
git checkout main
git pull
```

**2. Crea una rama para tu tarea:**

```bash
git checkout -b nombre-de-la-tarea
```

Nombres sugeridos:

| Tipo | Ejemplo |
|---|---|
| Funcionalidad nueva | `feature/modelo-usuario`, `feature/pantalla-agendamiento` |
| Corrección de error | `fix/validacion-imagen` |
| Documentación | `docs/readme` |

**3. Trabaja y haz commits en tu rama** (puedes hacer varios):

```bash
git add .
git commit -m "Agrega formulario de registro"
```

**4. Sube tu rama a GitHub:**

```bash
git push -u origin nombre-de-la-tarea
```

La primera vez se usa `-u origin nombre-de-la-tarea`; las siguientes veces basta con `git push`.

**5. Abre un Pull Request en GitHub:**

1. Entra al repositorio en github.com.
2. Aparecerá un aviso amarillo con el botón **Compare & pull request**. Presiónalo.
3. Escribe qué hiciste y qué requerimiento atiende (por ejemplo, "RF-01: registro e inicio de sesión").
4. Presiona **Create pull request**.

**6. Revisión:** otro integrante revisa los cambios. Si están bien, presiona **Merge pull request**. Así los cambios pasan a `main`.

**7. Vuelve a `main` y actualízala:**

```bash
git checkout main
git pull
```

Y para la siguiente tarea, vuelves al paso 2.

### Si tu rama quedó desactualizada

Si mientras trabajabas alguien unió cambios a `main`, trae esos cambios a tu rama:

```bash
git checkout main
git pull
git checkout nombre-de-la-tarea
git merge main
```

### Si aparece un conflicto

Un conflicto ocurre cuando dos personas cambiaron las mismas líneas de un archivo. VS Code marca las partes en conflicto con colores y botones:

- **Accept Current Change:** mantiene tu versión.
- **Accept Incoming Change:** mantiene la versión del otro.
- **Accept Both Changes:** mantiene ambas.

Elige la correcta (si tienes dudas, habla con quien hizo el otro cambio), guarda el archivo y luego:

```bash
git add .
git commit -m "Resuelve conflicto en models.py"
```

---

## 6. Base de datos y migraciones

**Todos usamos la misma base de datos en Supabase.** Lo que uno cree o borre, lo ven todos. Por eso los cambios en las tablas hay que coordinarlos.

### Qué es una migración

Cuando modificas un `models.py`, Django genera un archivo de migración con las instrucciones para crear o cambiar las tablas en la base de datos.

### Pasos al modificar un modelo

1. **Avisa en el grupo** que vas a modificar un modelo.
2. Haz `git pull` para tener las últimas migraciones.
3. Modifica el `models.py`.
4. Genera la migración:

```bash
python manage.py makemigrations
```

5. Aplícala a la base de datos:

```bash
python manage.py migrate
```

6. **Sube los archivos de migración** (las carpetas `migrations/`) junto con tu cambio, mediante un Pull Request.

### Reglas de migraciones

- **Siempre `git pull` antes de `makemigrations` y de `migrate`.**
- **Nunca borres ni edites a mano** archivos de migración que ya están en `main`.
- **Una sola persona a la vez** modifica modelos de una misma app.
- Si al hacer `git pull` llegan migraciones nuevas, ejecuta `python manage.py migrate` para aplicarlas.
- **No uses datos reales de pacientes.** Solo datos de prueba o inventados (RNF-07).

---

## 7. Versiones del proyecto

Cada entrega o avance importante se marca con una **etiqueta (tag)** en GitHub. Así siempre se puede volver a ver cómo estaba el proyecto en cada entrega.

### Versiones planificadas

| Versión | Contenido | Estado |
|---|---|---|
| `v0.1` | Proyecto Django conectado a Supabase y repositorio configurado | ✅ Lista |
| `v0.2` | Modelos de datos y migraciones (9 entidades) | ✅ Lista |
| `v0.3` | Registro e inicio de sesión con roles (CU-01) | ✅ Lista |
| `v0.4` | Carga de imagen, validación de calidad, reporte e historial (CU-03 a CU-09) | ✅ Lista |
| `v0.5` | Modelo de IA entrenado e integrado | ✅ Lista (se integró junto con la `v0.4`) |
| `v0.6` | Agendamiento, citas y notificaciones (CU-10 a CU-13) | ✅ Lista |
| `v0.7` | Administración y auditoría (CU-02) | ✅ Lista |
| `v1.0` | Versión de entrega final, con pruebas | ⏳ Siguiente |

Cuando una versión se termine, cambia su estado a **✅ Lista** en esta tabla, dentro del mismo Pull Request.

### Paso a paso: cómo trabajar una versión de principio a fin

Una versión puede tener una o varias partes (por ejemplo, la `v0.2` se hizo en dos Pull Requests). Cada parte sigue los pasos 1 a 7, y al final se cierra la versión con el paso 8.

**1. Avisa en el grupo** qué versión o parte vas a hacer y qué app vas a modificar, para que nadie trabaje en lo mismo.

**2. Parte desde `main` actualizada:**

```bash
git checkout main
git pull
```

Si llegaron migraciones nuevas, aplícalas (si no hay nada nuevo, dirá `No migrations to apply`):

```bash
python manage.py migrate
```

**3. Crea una rama para tu parte:**

```bash
git checkout -b feature/nombre-de-la-parte
```

Por ejemplo: `feature/registro-login` para la `v0.3`.

**4. Programa los cambios.** Si modificas algún `models.py`, sigue los pasos de la sección [6](#6-base-de-datos-y-migraciones):

```bash
python manage.py makemigrations
python manage.py migrate
```

**5. Prueba que funcione** antes de subir nada:

```bash
python manage.py runserver
```

Abre `http://127.0.0.1:8000/` (o `/admin/`) en el navegador y revisa lo que hiciste. Apaga el servidor con `Ctrl + C`.

**6. Revisa, guarda y sube tus cambios:**

```bash
git status
```

Comprueba que **no** aparezcan `.env`, `venv/` ni archivos comprimidos (`.rar`, `.zip`). Si aparecen, agrega solo las carpetas o archivos que cambiaste en vez de usar `git add .`:

```bash
git add cuentas
git commit -m "Agrega página de registro de pacientes"
git push -u origin feature/nombre-de-la-parte
```

**7. Abre el Pull Request** en GitHub (botón **Compare & pull request**), explica qué hiciste y qué requerimiento atiende (por ejemplo, "RF-01"), y pide a un compañero que lo revise y presione **Merge pull request** → **Confirm merge**.

**8. Cierra la versión** cuando todas sus partes estén unidas a `main` y el equipo esté de acuerdo:

```bash
git checkout main
git pull
git tag -a v0.3 -m "Registro e inicio de sesión con roles"
git push origin v0.3
```

Avisa en el grupo que la versión está lista para que todos hagan `git pull`.

### Cómo crear una versión

Solo se hace desde `main`, cuando todo funciona y el equipo está de acuerdo:

```bash
git checkout main
git pull
git tag -a v0.1 -m "Proyecto Django conectado a Supabase"
git push origin v0.1
```

Las versiones quedan visibles en GitHub, en la sección **Tags** o **Releases** del repositorio.

### Cómo ver una versión anterior

```bash
git checkout v0.1
```

Para volver al estado actual:

```bash
git checkout main
```

---

## 8. Reglas del equipo

1. **`git pull` siempre antes de empezar a trabajar.**
2. **Nadie trabaja directo en `main`**: cada tarea va en su propia rama y entra a `main` por Pull Request.
3. **Commits pequeños y frecuentes**, con mensajes claros.
4. **Cada uno trabaja preferentemente en su app** para evitar conflictos.
5. **Avisar en el grupo antes de modificar un `models.py`.**
6. **Nunca subir el `.env`** ni escribir contraseñas en el código.
7. **Si instalas un paquete nuevo**, actualiza la lista y avisa al grupo:

```bash
pip freeze > requirements.txt
```

8. **No subir código que no funcione a `main`.** Prueba antes con:

```bash
python manage.py runserver
```

9. **Solo datos de prueba**, nunca datos reales de pacientes.
10. **Si algo se rompe, avisa en el grupo** antes de intentar arreglarlo a la fuerza.

---

## 9. Problemas frecuentes

| Problema | Causa probable | Solución |
|---|---|---|
| `git` o `python` "no se reconoce" | El programa no está instalado o la terminal se abrió antes de instalarlo | Instálalo y **cierra y vuelve a abrir VS Code** (o reinicia el PC) |
| Error rojo al activar `venv` | PowerShell bloquea scripts | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` y responde **S** |
| No aparece `(venv)` en la terminal | El entorno no está activo | `venv\Scripts\activate` |
| `ModuleNotFoundError: No module named 'django'` | Entorno no activo o paquetes no instalados | Activa el entorno y ejecuta `pip install -r requirements.txt` |
| `password authentication failed` | Contraseña incorrecta en el `.env` | Revisa la línea `DB_PASSWORD=` (sin espacios, sin comillas, sin repetir el nombre) y guarda el archivo |
| `no password supplied` | La línea `DB_PASSWORD=` está vacía | Escribe la contraseña y guarda |
| No conecta y antes funcionaba | Supabase pausa los proyectos gratuitos tras días sin uso | Entra a supabase.com y reactiva el proyecto |
| `git push` rechazado | Hay cambios nuevos en GitHub que no tienes | `git pull` y luego `git push` |
| Conflicto al hacer `git pull` o `merge` | Dos personas cambiaron las mismas líneas | Ver [Si aparece un conflicto](#si-aparece-un-conflicto) |
| El `.env` aparece en `git status` | El `.gitignore` no está funcionando | **No hagas commit.** Avisa al grupo |
| Error al instalar `torch` que menciona una ruta o un archivo que no existe | Windows limita el largo de las rutas de archivos | Activa las rutas largas (ver abajo) y vuelve a ejecutar `pip install -r requirements.txt` |
| No llegan los correos | Falta `EMAIL_USER` o `EMAIL_PASSWORD` en el `.env`, o la clave tiene espacios | Revisa el `.env`, guarda y **reinicia** `runserver`. Mira también la carpeta Spam |
| `SMTPAuthenticationError` en la terminal | Se usó la contraseña normal de Gmail | Usa la **contraseña de aplicación** de 16 letras |
| Un profesional no aparece al agendar | No está verificado o no tiene horarios futuros | El administrador lo verifica en **Administración → Profesionales** y el profesional publica bloques en **Mis horarios** |
| La evaluación queda como "No completada" | El modelo no cargó (por ejemplo, falta instalar `torch`) | Revisa la terminal donde corre `runserver`; instala los paquetes y presiona **Reintentar el análisis** |

**Activar las rutas largas en Windows:** abre PowerShell **como administrador** y ejecuta:

```powershell
New-ItemProperty -Path "HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem" -Name "LongPathsEnabled" -Value 1 -PropertyType DWORD -Force
```

Luego reinicia el PC.
