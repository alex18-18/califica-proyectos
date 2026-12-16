# GCO · Plataforma de Calificación de Proyectos

Página web sencilla con identidad visual de **GCO · Equipo Corporativo** para que el público califique los proyectos que se exponen.
Se inspira en Mentimeter (entrar desde el celular, sin cuentas y viendo resultados en vivo),
pero está pensada solo para **calificar exposiciones**.

- ✅ **No usa base de datos**: todo se guarda solo en `src/datos.json`.
- ✅ **Los votantes no instalan nada**: escanean un QR o abren un enlace en el celular.
- ✅ **Un voto por persona y por proyecto**: lo controla el servidor, no solo el navegador.
- ✅ **En vivo**: número de participantes, votos de cada proyecto y ranking.
- ✅ Solo necesita **Python 3** en el computador del organizador.

---

## 1. Cómo iniciarlo (el día de la exposición)

1. Conecta el computador al **mismo Wi-Fi** que va a usar el público.
2. Haz doble clic en **`INICIAR.bat`**.
   - Se abre una ventana negra con el **enlace para votar** y el **PIN del organizador**.
   - El navegador abre solo el **panel del organizador** (`http://localhost:8000/admin`).
3. En tu propio computador el **PIN se llena automáticamente** y entras directo al panel (si abres `/admin` desde otro equipo, te pedirá el PIN que aparece en la ventana negra).
4. En **Ajustes** cambia el título, la escala (1–5 estrellas o 1–10) y los criterios.
5. En **Proyectos** agrega los trabajos (también puedes agregarlos durante el evento).
6. Pulsa **🖥️ Abrir pantalla del proyector** y muéstrala en el video beam (tecla F11 = pantalla completa).

> La primera vez, Windows puede preguntar si Python puede usar la red: elige **Permitir** (redes privadas).
> Si no lo permites, los celulares no van a poder entrar.

## 2. Durante las exposiciones

| Momento | Qué hace el organizador | Qué ve el público |
|---|---|---|
| Antes de empezar | Muestra la pantalla del proyector con el QR | Escanea y escribe su nombre |
| Termina un equipo | Pulsa **▶ Abrir votación** en ese proyecto | En el celular aparece "Puedes calificar ahora" |
| Siguiente equipo | Pulsa **▶ Abrir votación** en el siguiente (el anterior se cierra solo) | Califica el nuevo proyecto |
| Al final | Activa **Mostrar ranking en la pantalla** | El proyector muestra el podio con animación |
| Después | **⬇️ Exportar a Excel** | — |

Si prefieres que voten todo al final, usa **Abrir todos a la vez**.

## 3. Reglas de votación

- Cada persona se registra con su nombre. **No se aceptan dos personas con el mismo nombre**
  (no importan mayúsculas ni tildes: "María López" = "maria lopez").
- El celular recuerda a la persona: si cierra el navegador y vuelve a entrar, sigue con su sesión.
- **Solo se puede calificar una vez cada proyecto**, y solo mientras su votación esté abierta.
  La calificación no se puede cambiar.
- Se califican todos los criterios; el comentario es opcional.
- Si alguien se registró mal, en **Participantes → Quitar** se borra y puede entrar de nuevo.

## 4. Resultados

- **Promedio por criterio** y **promedio general** de cada proyecto (sobre 5 o sobre 10).
- El ranking se ordena por promedio general; si hay empate, gana el que tenga más votos.
- **Exportar a Excel** descarga un CSV con el resumen y el detalle de cada voto (quién, qué nota y comentario).

## 5. Preguntas frecuentes

**¿Se pierden los votos si se cierra la ventana?** No. Todo queda en `src/datos.json`; al iniciar de nuevo, sigue igual.

**¿Cómo hago una prueba y luego la borro?** En **Ajustes → Borrar votos y participantes**.

**El celular no abre el enlace.** Revisa que esté en el mismo Wi-Fi (no con datos móviles) y que el firewall
de Windows permita a Python. Algunas redes de invitados bloquean la conexión entre equipos; en ese caso puedes
compartir internet desde el celular del organizador (punto de acceso) y conectar ahí el computador y el público.

**¿Y si la gente no está en la misma red?** Con una herramienta gratuita de túnel, como
`cloudflared tunnel --url http://localhost:8000`, se crea un enlace público temporal que funciona desde cualquier lugar.

**El puerto 8000 está ocupado.** Abre una terminal en `src` y ejecuta `python servidor.py 8080`.

**¿El QR necesita internet?** No, si está instalado el paquete opcional `qrcode` (`pip install qrcode`).
Si no está, el QR se genera con un servicio en línea.

## 6. Archivos

```
INICIAR.bat            ← doble clic para arrancar
src/servidor.py        ← servidor (solo usa Python, sin instalar nada más)
src/datos.json         ← votos y configuración (se crea solo)
src/static/index.html  ← página del votante (celular)
src/static/admin.html  ← panel del organizador
src/static/pantalla.html ← pantalla para el proyector
test/prueba_api.py     ← prueba automática (con el servidor en el puerto 8765)
```
