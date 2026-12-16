# Cómo subir la página a un enlace público gratuito (Render.com)

Con esto tendrás un enlace tipo `https://califica-proyectos-gco.onrender.com` que funciona desde **cualquier celular** (con datos móviles 4G/5G o cualquier Wi-Fi), sin bloqueos de red ni firewall y con código QR automático.

**Costo:** \$0 (plan gratuito de Render, no pide tarjeta de crédito).  
**Tiempo estimado:** 5 minutos.

---

## Paso 1: Subir el proyecto a GitHub

1. Entra a [github.com](https://github.com) e inicia sesión (o crea una cuenta gratis).
2. Haz clic en **New repository** (Nuevo repositorio), ponle por ejemplo `califica-proyectos-gco`, déjalo en **Private** (o Public) y créalo.
3. Sube los archivos de esta carpeta (`C:\Calificacion de proyectos gco`) a ese repositorio:
   - **Opción fácil (sin comandos):** en GitHub haz clic en **uploading an existing file** y arrastra las carpetas `src`, `docs` y los archivos `requirements.txt`, `render.yaml`, `Procfile`, `.gitignore`.
   - **Opción con Git (si lo tienes instalado):**
     ```powershell
     cd "C:\Calificacion de proyectos gco"
     git init
     git add .
     git commit -m "Plataforma de calificacion GCO"
     git branch -M main
     git remote add origin https://github.com/TU_USUARIO/califica-proyectos-gco.git
     git push -u origin main
     ```

---

## Paso 2: Publicar gratis en Render.com

1. Entra a [render.com](https://render.com) y regístrate con tu cuenta de **GitHub**.
2. En el panel superior haz clic en **New + → Blueprint** (o **Web Service**):
   - **Si eliges Blueprint (lo más rápido):** selecciona tu repositorio `califica-proyectos-gco`. Render leerá automáticamente el archivo `render.yaml` y configurará todo solo.
   - **Si eliges Web Service:** selecciona el repositorio y verifica estos 3 datos:
     - **Runtime:** `Python 3`
     - **Build Command:** `pip install -r requirements.txt`
     - **Start Command:** `python src/servidor.py`
     - **Instance Type:** `Free`
     - En **Environment Variables**, agrega `PIN_ADMIN` con el PIN que quieras usar (por ejemplo `2026` o uno secreto).
3. Haz clic en **Deploy** y espera ~1 minuto a que aparezca **Live**.

---

## Paso 3: Tus enlaces listos para el viernes

Cuando Render termine, te dará una dirección como `https://califica-proyectos-gco.onrender.com`:

- **Para el público (votantes):** `https://TU-ENLACE.onrender.com/`  
  *(El código QR de la pantalla y del panel apunta automáticamente a este enlace HTTPS).*
- **Panel del organizador:** `https://TU-ENLACE.onrender.com/admin`  
  *(Te pedirá el `PIN_ADMIN` que configuraste — por defecto `2026` en `render.yaml`; cámbialo antes del evento si quieres).*
- **Pantalla para el proyector:** `https://TU-ENLACE.onrender.com/pantalla`

---

## Consejos importantes para el día del evento (plan gratuito)

1. **Abre la página 10 minutos antes:** el plan gratuito de Render "duerme" el servidor si nadie lo visita durante 15 minutos y al despertar tarda ~30 segundos (y limpia `datos.json`).
2. **Mantén abierto `/admin` o `/pantalla` durante toda la jornada:** esas dos páginas consultan al servidor cada 2–3 segundos, así que **mientras alguna esté abierta en tu navegador, el servidor nunca se dormirá ni perderá los votos**.
3. **Exporta los resultados al terminar:** apenas finalicen las votaciones, haz clic en **⬇️ Exportar Excel** en `/admin` para descargar el archivo CSV con el resumen y cada voto en tu computador.
4. **Cambia el PIN antes del viernes:** en Render → tu servicio → **Environment**, cambia `PIN_ADMIN` de `2026` al número que prefieras y guarda.
