# Publicar en Render

Guía para dejar la aplicación en línea. Se escribió con la presentación
en mente: lo que puede fallar en vivo está marcado.

## Antes de empezar

El repositorio tiene que estar subido a GitHub con todo lo nuevo. Render
despliega desde ahí, no desde tu disco.

## 1. Crear el servicio

En <https://render.com> → **New** → **Web Service** → conectar el
repositorio del equipo.

Render lee `render.yaml` y propone los valores correctos. Si los pide a
mano:

| Campo | Valor |
|---|---|
| Runtime | Python 3 |
| Region | **Oregon (US West)** |
| Build command | `./build.sh` |
| Start command | ver abajo |
| Plan | Free |

La región importa: Supabase está en `us-west-2`. Elegir otra agrega
cientos de milisegundos a **cada** imagen y **cada** consulta.

### El comando de arranque

```
gunicorn config.wsgi:application --workers 1 --threads 4 --timeout 120 --bind 0.0.0.0:$PORT
```

**`--workers 1` no es negociable.** El modelo de riesgo ocupa 346 MB
medidos, y cada worker carga su propia copia. El plan gratuito da 512 MB:
con dos workers el servicio muere al arrancar. Los hilos comparten
memoria, así que dan concurrencia sin duplicar el modelo.

## 2. Variables de entorno

En **Environment** del servicio. Ninguna va al repositorio.

| Variable | Valor |
|---|---|
| `SECRET_KEY` | una nueva, distinta a la de desarrollo |
| `DEBUG` | `False` |
| `ALLOWED_HOSTS` | `salud-oral.onrender.com` (el dominio que te dé Render) |
| `CSRF_TRUSTED_ORIGINS` | `https://salud-oral.onrender.com` |
| `PRECARGAR_MODELO` | `True` |
| `DB_NAME` `DB_USER` `DB_PASSWORD` `DB_HOST` `DB_PORT` `DB_SSLMODE` | los mismos del `.env` |
| `SUPABASE_URL` | `https://qzbnqhnbmicqxalwtuqe.supabase.co` |
| `SUPABASE_SERVICE_KEY` | la clave secreta del panel de Supabase |
| `SUPABASE_BUCKET` | `salud-oral` |

Si falta `CSRF_TRUSTED_ORIGINS`, **todos los formularios fallan con 403**
y el error no dice por qué. Es el tropiezo más común.

Si falta `SUPABASE_SERVICE_KEY`, la aplicación arranca igual pero guarda
las fotos en el disco del servidor, **y cada despliegue las borra**. No
avisa: hay que revisarlo.

## 3. Qué revisar cuando termine

1. Abrir el dominio. Debe redirigir a HTTPS solo.
2. Entrar con una cuenta y subir una foto de perfil.
3. Confirmar en Supabase → Storage → bucket `salud-oral` que el archivo
   aparece. Si no está, falta la variable del punto anterior.
4. Hacer una evaluación completa. La primera puede tardar más.

## El plan gratuito duerme

Tras **15 minutos sin visitas**, Render apaga el servicio. La siguiente
visita lo despierta y tarda **unos 50 segundos**, más lo que demore
cargar el modelo.

**Para la presentación: abre la página 5 minutos antes y haz una
evaluación de prueba.** Eso despierta el servicio y deja el modelo
cargado en memoria. Si entras en frío delante del público, el primer
minuto es una pantalla en blanco.

## Lo que queda pendiente

- El correo sale por consola salvo que se configuren las variables
  `EMAIL_*`. Las notificaciones internas sí funcionan.
- El plan gratuito no garantiza los 512 MB bajo carga. Con un solo
  usuario a la vez alcanza; con varios evaluando simultáneamente, no.
