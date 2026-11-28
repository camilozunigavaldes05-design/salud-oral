#!/usr/bin/env bash
# Lo que Render corre antes de levantar el servicio.
set -o errexit

pip install -r requirements.txt

# Junta los estaticos para que WhiteNoise los sirva. Falla si alguna
# plantilla apunta a un archivo que no existe, lo que es deseable: mejor
# que reviente el despliegue a que el sitio quede sin estilos.
python manage.py collectstatic --no-input

# La base es la misma de siempre (Supabase), asi que esto normalmente no
# tiene nada que aplicar. Se deja porque olvidarlo es el error clasico.
python manage.py migrate
