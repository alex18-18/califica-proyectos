# -*- coding: utf-8 -*-
"""
Califica - Votacion en vivo para exposiciones de proyectos.

Sin base de datos: todo vive en memoria y se respalda automaticamente
en el archivo datos.json (al lado de este script).
Solo necesita Python 3. (Opcional: 'pip install qrcode' para QR sin internet).

Uso:  python servidor.py            -> puerto 8000
      python servidor.py 9000       -> otro puerto
"""
import csv
import hashlib
import io
import json
import os
import secrets
import socket
import sys
import threading
import time
import unicodedata
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlparse

BASE = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(BASE, "static")
ARCHIVO = os.path.join(BASE, "datos.json")
PUERTO = int(sys.argv[1]) if len(sys.argv) > 1 else int(os.environ.get("PORT") or os.environ.get("PUERTO") or "8000")
PIN_ENV = (os.environ.get("PIN_ADMIN") or "").strip()
URL_ENV = (os.environ.get("URL_PUBLICA") or "").strip().rstrip("/")

LOCK = threading.RLock()
SESIONES_ADMIN = {}  # token -> expiracion


# ----------------------------------------------------------------- datos ---
def datos_iniciales():
    return {
        "pin": PIN_ENV or f"{secrets.randbelow(10000):04d}",
        "config": {
            "titulo": "Exposición de Proyectos GCO",
            "escala": 5,
            "criterios": [
                {"id": "c1", "nombre": "Dominio del tema"},
                {"id": "c2", "nombre": "Claridad al exponer"},
                {"id": "c3", "nombre": "Creatividad e innovación"},
            ],
            "mostrar_resultados": False,
            "pedir_comentario": True,
            "jurados": ["Carlos Serna", "Maria Elena Molina", "Jorge Herrera"],
        },
        "proyectos": [],
        "votantes": {},
        "votos": [],
        "seq": 1,
    }


def cargar():
    if os.path.exists(ARCHIVO):
        try:
            with open(ARCHIVO, "r", encoding="utf-8") as f:
                d = json.load(f)
            base = datos_iniciales()
            for k, v in base.items():
                d.setdefault(k, v)
            for k, v in base["config"].items():
                d["config"].setdefault(k, v)
            return d
        except Exception as e:  # archivo dañado: se respalda y se empieza limpio
            print("No se pudo leer datos.json:", e)
            os.replace(ARCHIVO, ARCHIVO + f".danado-{int(time.time())}")
    return datos_iniciales()


D = cargar()
if PIN_ENV:
    D["pin"] = PIN_ENV


def guardar():
    tmp = ARCHIVO + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(D, f, ensure_ascii=False, indent=1)
    os.replace(tmp, ARCHIVO)


def nuevo_id(prefijo):
    D["seq"] += 1
    return f"{prefijo}{D['seq']}"


def normalizar(texto):
    t = unicodedata.normalize("NFKD", texto or "")
    t = "".join(c for c in t if not unicodedata.combining(c))
    return " ".join(t.lower().split())


def limpiar(texto, maximo):
    return " ".join(str(texto or "").split())[:maximo]


def proyecto(pid):
    return next((p for p in D["proyectos"] if p["id"] == pid), None)


def resultados():
    """Calcula promedio por criterio, general y desglose jurados vs publico."""
    crit = D["config"]["criterios"]
    salida = []
    for p in D["proyectos"]:
        vs = [v for v in D["votos"] if v["proyecto"] == p["id"]]
        por_crit = {}
        for c in crit:
            vals = [v["puntajes"][c["id"]] for v in vs if c["id"] in v["puntajes"]]
            por_crit[c["id"]] = round(sum(vals) / len(vals), 2) if vals else None
        prom = lambda lista: round(sum(lista) / len(lista), 2) if lista else None
        generales = [sum(v["puntajes"].values()) / len(v["puntajes"]) for v in vs if v["puntajes"]]
        jur = [sum(v["puntajes"].values()) / len(v["puntajes"]) for v in vs
               if v["puntajes"] and D["votantes"].get(v["votante"], {}).get("rol") == "jurado"]
        pub = [sum(v["puntajes"].values()) / len(v["puntajes"]) for v in vs
               if v["puntajes"] and D["votantes"].get(v["votante"], {}).get("rol") != "jurado"]
        salida.append({
            "id": p["id"], "nombre": p["nombre"], "equipo": p.get("equipo", ""),
            "estado": p["estado"], "votos": len(vs),
            "promedio": prom(generales),
            "votos_jurados": len(jur), "promedio_jurados": prom(jur),
            "votos_publico": len(pub), "promedio_publico": prom(pub),
            "por_criterio": por_crit,
        })
    ranking = sorted([r for r in salida if r["votos"]], key=lambda r: (-r["promedio"], -r["votos"]))
    for i, r in enumerate(ranking):
        r["puesto"] = i + 1
    return salida, ranking


def ip_local():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))  # no envia nada, solo elige la interfaz
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        try:
            return socket.gethostbyname(socket.gethostname())
        except Exception:
            return "127.0.0.1"


# ------------------------------------------------------------------ http ---
TIPOS = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".js": "application/javascript; charset=utf-8", ".svg": "image/svg+xml",
         ".png": "image/png", ".ico": "image/x-icon", ".json": "application/json"}
RUTAS = {"/": "index.html", "/admin": "admin.html", "/pantalla": "pantalla.html"}


class ErrorApi(Exception):
    def __init__(self, mensaje, codigo=400):
        super().__init__(mensaje)
        self.mensaje, self.codigo = mensaje, codigo


class Manejador(BaseHTTPRequestHandler):
    server_version = "Califica/1.0"

    def log_message(self, fmt, *args):
        pass  # consola limpia

    # -- utilidades --
    def enviar(self, cuerpo, tipo="application/json; charset=utf-8", codigo=200, extra=None):
        if isinstance(cuerpo, (dict, list)):
            cuerpo = json.dumps(cuerpo, ensure_ascii=False)
        if isinstance(cuerpo, str):
            cuerpo = cuerpo.encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(cuerpo)

    def cuerpo(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > 100_000:
            raise ErrorApi("Solicitud demasiado grande")
        if not n:
            return {}
        try:
            return json.loads(self.rfile.read(n).decode("utf-8"))
        except Exception:
            raise ErrorApi("Datos inválidos")

    def galleta(self, nombre):
        c = cookies.SimpleCookie(self.headers.get("Cookie", ""))
        return c[nombre].value if nombre in c else None

    def es_admin(self):
        t = self.galleta("califica_admin")
        return bool(t and SESIONES_ADMIN.get(t, 0) > time.time())

    # -- verbos --
    def do_HEAD(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()

    def do_GET(self):
        self.atender("GET")

    def do_POST(self):
        self.atender("POST")

    def atender(self, metodo):
        url = urlparse(self.path)
        ruta, q = url.path.rstrip("/") or "/", parse_qs(url.query)
        try:
            if ruta.startswith("/api/"):
                if ruta.startswith("/api/admin/") and ruta != "/api/admin/login" and not self.es_admin():
                    raise ErrorApi("Sesión de organizador vencida. Ingresa el PIN de nuevo.", 401)
                fn = getattr(self, "api_" + metodo.lower() + "_" + ruta[5:].replace("/", "_").replace(".", "_"), None)
                if not fn:
                    raise ErrorApi("No encontrado", 404)
                with LOCK:
                    r = fn(q) if metodo == "GET" else fn(self.cuerpo())
                if r is not None:
                    self.enviar(r)
            elif metodo == "GET":
                self.estatico(ruta)
            else:
                raise ErrorApi("No encontrado", 404)
        except ErrorApi as e:
            self.enviar({"error": e.mensaje}, codigo=e.codigo)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:
            print("Error:", repr(e))
            self.enviar({"error": "Error interno del servidor"}, codigo=500)

    def estatico(self, ruta):
        nombre = RUTAS.get(ruta, ruta.lstrip("/"))
        archivo = os.path.realpath(os.path.join(STATIC, nombre))
        if not archivo.startswith(os.path.realpath(STATIC)) or not os.path.isfile(archivo):
            raise ErrorApi("Página no encontrada", 404)
        with open(archivo, "rb") as f:
            self.enviar(f.read(), TIPOS.get(os.path.splitext(archivo)[1], "application/octet-stream"))

    def url_publica(self):
        if URL_ENV:
            return URL_ENV + "/"
        host = (self.headers.get("X-Forwarded-Host") or self.headers.get("Host") or "").split(",")[0].strip()
        solo_host = host.split(":")[0].lower()
        if host and solo_host not in ("localhost", "127.0.0.1", "[::1]", "::1"):
            proto = (self.headers.get("X-Forwarded-Proto") or "").split(",")[0].strip().lower()
            if not proto:
                proto = "http" if solo_host.replace(".", "").isdigit() else "https"
            return f"{proto}://{host}/"
        return f"http://{ip_local()}:{PUERTO}/"

    # ------------------------------------------------------ API publica ---
    def api_get_info(self, q):
        return {"url": self.url_publica(), "titulo": D["config"]["titulo"]}

    def api_get_qr(self, q):
        dato = (q.get("d") or [""])[0][:500]
        try:
            import qrcode
            import qrcode.image.svg
            img = qrcode.make(dato, image_factory=qrcode.image.svg.SvgPathFillImage, border=1)
            buf = io.BytesIO()
            img.save(buf)
            self.enviar(buf.getvalue(), "image/svg+xml")
        except ImportError:  # sin libreria: usa un servicio publico de QR
            self.send_response(302)
            self.send_header("Location", "https://api.qrserver.com/v1/create-qr-code/?size=400x400&margin=8&data=" + quote(dato))
            self.end_headers()

    def api_get_estado(self, q):
        token = (q.get("t") or [""])[0]
        votante = D["votantes"].get(token)
        votados = {v["proyecto"] for v in D["votos"] if v["votante"] == token}
        c = D["config"]
        jurados_activos = [v["norm"] for v in D["votantes"].values() if v.get("rol") == "jurado"]
        return {
            "titulo": c["titulo"], "escala": c["escala"], "criterios": c["criterios"],
            "pedir_comentario": c["pedir_comentario"],
            "jurados": c.get("jurados", []),
            "jurados_activos": jurados_activos,
            "votante": votante["nombre"] if votante else None,
            "rol": votante.get("rol", "votante") if votante else None,
            "proyectos": [{"id": p["id"], "nombre": p["nombre"], "equipo": p.get("equipo", ""),
                           "descripcion": p.get("descripcion", ""), "estado": p["estado"],
                           "votado": p["id"] in votados} for p in D["proyectos"]],
        }

    def api_post_unirse(self, b):
        token = b.get("token") or ""
        if token in D["votantes"]:
            v = D["votantes"][token]
            return {"token": token, "nombre": v["nombre"], "rol": v.get("rol", "votante")}
        rol = "jurado" if b.get("rol") == "jurado" else "votante"
        nombre = limpiar(b.get("nombre"), 40)
        if rol == "jurado":
            mapa = {normalizar(j): j for j in D["config"].get("jurados", [])}
            norm = normalizar(nombre)
            if norm not in mapa:
                raise ErrorApi("Selecciona un jurado válido de la lista.")
            nombre = mapa[norm]
        else:
            if len(nombre) < 2:
                raise ErrorApi("Escribe tu nombre (mínimo 2 letras).")
            norm = normalizar(nombre)
        if any(v["norm"] == norm for v in D["votantes"].values()):
            msg = ("Ese jurado ya ingresó desde otro dispositivo. Si eres tú, entra desde el mismo celular."
                   if rol == "jurado" else
                   "Ya hay alguien registrado con ese nombre. Si eres tú, entra desde el "
                   "mismo celular que usaste antes; si no, agrega tu apellido.")
            raise ErrorApi(msg, 409)
        token = secrets.token_urlsafe(18)
        D["votantes"][token] = {"nombre": nombre, "norm": norm, "rol": rol, "fecha": time.time(),
                                "ip": self.client_address[0]}
        guardar()
        return {"token": token, "nombre": nombre, "rol": rol}

    def api_post_votar(self, b):
        token = b.get("token") or ""
        if token not in D["votantes"]:
            raise ErrorApi("Primero debes registrarte con tu nombre.", 401)
        p = proyecto(b.get("proyecto"))
        if not p:
            raise ErrorApi("Ese proyecto ya no existe.", 404)
        if p["estado"] != "abierto":
            raise ErrorApi("La votación de este proyecto no está abierta en este momento.", 409)
        if any(v["proyecto"] == p["id"] and v["votante"] == token for v in D["votos"]):
            raise ErrorApi("Ya calificaste este proyecto. Solo se permite un voto por persona.", 409)
        escala, puntajes, recibidos = D["config"]["escala"], {}, b.get("puntajes") or {}
        for c in D["config"]["criterios"]:
            try:
                val = int(recibidos.get(c["id"]))
            except (TypeError, ValueError):
                raise ErrorApi(f"Falta calificar: {c['nombre']}")
            if not 1 <= val <= escala:
                raise ErrorApi(f"Calificación fuera de rango en: {c['nombre']}")
            puntajes[c["id"]] = val
        D["votos"].append({"proyecto": p["id"], "votante": token, "puntajes": puntajes,
                           "comentario": limpiar(b.get("comentario"), 300), "fecha": time.time()})
        guardar()
        return {"ok": True}

    def api_get_pantalla(self, q):
        todos, ranking = resultados()
        c = D["config"]
        return {
            "titulo": c["titulo"], "escala": c["escala"],
            "participantes": len(D["votantes"]), "total_votos": len(D["votos"]),
            "proyectos": [{"id": r["id"], "nombre": r["nombre"], "equipo": r["equipo"],
                           "estado": r["estado"], "votos": r["votos"]} for r in todos],
            "mostrar_resultados": c["mostrar_resultados"],
            "ranking": [{k: r[k] for k in ("puesto", "nombre", "equipo", "promedio", "votos")}
                        for r in ranking] if c["mostrar_resultados"] else [],
        }

    # -------------------------------------------------- API organizador ---
    def es_local(self):
        """True solo si la peticion viene de este mismo computador (y no de un tunel)."""
        ip = self.client_address[0].replace("::ffff:", "")
        reenviado = self.headers.get("X-Forwarded-For") or self.headers.get("Cf-Connecting-Ip")
        return ip in ("127.0.0.1", "::1") and not reenviado

    def api_get_pista(self, q):
        return {"pin": D["pin"] if self.es_local() else None}

    def api_post_admin_login(self, b):
        if str(b.get("pin", "")).strip() != D["pin"]:
            time.sleep(0.6)
            raise ErrorApi("PIN incorrecto", 401)
        t = secrets.token_urlsafe(24)
        SESIONES_ADMIN[t] = time.time() + 12 * 3600
        self.enviar({"ok": True}, extra={"Set-Cookie": f"califica_admin={t}; Path=/; HttpOnly; SameSite=Lax; Max-Age=43200"})

    def api_get_admin_estado(self, q):
        todos, ranking = resultados()
        nombres = {t: v["nombre"] for t, v in D["votantes"].items()}
        conteo = {}
        for v in D["votos"]:
            conteo[v["votante"]] = conteo.get(v["votante"], 0) + 1
        comentarios = [{"proyecto": v["proyecto"], "autor": nombres.get(v["votante"], "?"),
                        "rol": D["votantes"].get(v["votante"], {}).get("rol", "votante"),
                        "texto": v["comentario"], "fecha": v["fecha"]}
                       for v in D["votos"] if v["comentario"]]
        return {
            "config": D["config"], "proyectos": D["proyectos"], "resultados": todos,
            "ranking": ranking, "url": self.url_publica(),
            "votantes": sorted([{"token": t, "nombre": v["nombre"], "rol": v.get("rol", "votante"),
                                 "votos": conteo.get(t, 0), "fecha": v["fecha"]}
                                for t, v in D["votantes"].items()],
                               key=lambda x: (0 if x["rol"] == "jurado" else 1, x["fecha"])),
            "comentarios": sorted(comentarios, key=lambda x: -x["fecha"]),
            "total_votos": len(D["votos"]),
        }

    def api_post_admin_config(self, b):
        c = D["config"]
        if "titulo" in b:
            c["titulo"] = limpiar(b["titulo"], 80) or "Exposición de proyectos"
        if "pedir_comentario" in b:
            c["pedir_comentario"] = bool(b["pedir_comentario"])
        if "mostrar_resultados" in b:
            c["mostrar_resultados"] = bool(b["mostrar_resultados"])
        if "jurados" in b and isinstance(b["jurados"], list):
            vistos, lista = set(), []
            for j in b["jurados"]:
                nom = limpiar(j, 40)
                if len(nom) >= 2 and normalizar(nom) not in vistos:
                    vistos.add(normalizar(nom))
                    lista.append(nom)
            c["jurados"] = lista
        if "escala" in b or "criterios" in b:
            escala = int(b.get("escala", c["escala"]))
            nuevos = []
            for cr in b.get("criterios", c["criterios"]):
                nom = limpiar(cr.get("nombre"), 50)
                if nom:
                    nuevos.append({"id": cr.get("id") or nuevo_id("c"), "nombre": nom})
            if not nuevos:
                raise ErrorApi("Debe existir al menos un criterio.")
            if escala not in (5, 10):
                raise ErrorApi("La escala debe ser 5 o 10.")
            cambia = escala != c["escala"] or [x["id"] for x in nuevos] != [x["id"] for x in c["criterios"]]
            if cambia and D["votos"]:
                raise ErrorApi("Ya hay votos registrados. Para cambiar la escala o agregar/quitar "
                               "criterios primero borra los votos (pestaña Ajustes).", 409)
            c["escala"], c["criterios"] = escala, nuevos
        guardar()
        return {"ok": True}

    def api_post_admin_proyecto(self, b):
        nombre = limpiar(b.get("nombre"), 80)
        if not nombre:
            raise ErrorApi("El proyecto necesita un nombre.")
        datos = {"nombre": nombre, "equipo": limpiar(b.get("equipo"), 120),
                 "descripcion": limpiar(b.get("descripcion"), 240)}
        p = proyecto(b.get("id")) if b.get("id") else None
        if p:
            p.update(datos)
        else:
            D["proyectos"].append({"id": nuevo_id("p"), "estado": "pendiente", **datos})
        guardar()
        return {"ok": True}

    def api_post_admin_eliminar(self, b):
        pid = b.get("id")
        D["proyectos"] = [p for p in D["proyectos"] if p["id"] != pid]
        D["votos"] = [v for v in D["votos"] if v["proyecto"] != pid]
        guardar()
        return {"ok": True}

    def api_post_admin_mover(self, b):
        ps, i = D["proyectos"], next((i for i, p in enumerate(D["proyectos"]) if p["id"] == b.get("id")), None)
        j = (i if i is not None else 0) + (1 if b.get("dir") == "abajo" else -1)
        if i is not None and 0 <= j < len(ps):
            ps[i], ps[j] = ps[j], ps[i]
            guardar()
        return {"ok": True}

    def api_post_admin_estado(self, b):
        estado = b.get("estado")
        if estado not in ("pendiente", "abierto", "cerrado"):
            raise ErrorApi("Estado inválido")
        if b.get("id") == "todos":
            for p in D["proyectos"]:
                p["estado"] = estado
        else:
            p = proyecto(b.get("id"))
            if not p:
                raise ErrorApi("Proyecto no encontrado", 404)
            if estado == "abierto" and b.get("exclusivo"):
                for otro in D["proyectos"]:  # cierra el que estaba exponiendo
                    if otro["estado"] == "abierto":
                        otro["estado"] = "cerrado"
            p["estado"] = estado
        guardar()
        return {"ok": True}

    def api_post_admin_quitar_votante(self, b):
        t = b.get("token")
        D["votantes"].pop(t, None)
        D["votos"] = [v for v in D["votos"] if v["votante"] != t]
        guardar()
        return {"ok": True}

    def api_post_admin_reiniciar(self, b):
        que = b.get("que")
        if que == "votos":
            D["votos"], D["votantes"] = [], {}
            for p in D["proyectos"]:
                p["estado"] = "pendiente"
        elif que == "todo":
            pin = D["pin"]
            D.clear()
            D.update(datos_iniciales())
            D["pin"] = pin
        else:
            raise ErrorApi("Opción inválida")
        guardar()
        return {"ok": True}

    def api_get_admin_exportar_csv(self, q):
        todos, _ = resultados()
        crit = D["config"]["criterios"]
        nombres = {t: v["nombre"] for t, v in D["votantes"].items()}
        nproy = {p["id"]: p["nombre"] for p in D["proyectos"]}
        orden_proy = {r["id"]: i for i, r in enumerate(sorted(todos, key=lambda r: (r.get("puesto") or 999)))}
        fmt = lambda x: f"{x:.2f}" if x is not None else ""
        buf = io.StringIO()
        w = csv.writer(buf, delimiter=";")
        w.writerow(["RESUMEN POR PROYECTO (RANKING)"])
        w.writerow(["Puesto", "Proyecto", "Equipo", "Total Votos", "Promedio Final",
                    "Votos Jurados", "Promedio Jurados", "Votos Público", "Promedio Público"] +
                   [f"Prom. {c['nombre']}" for c in crit])
        orden = sorted(todos, key=lambda r: (r.get("puesto") or 999))
        for r in orden:
            w.writerow([r.get("puesto", "-"), r["nombre"], r["equipo"], r["votos"],
                        fmt(r["promedio"]),
                        r.get("votos_jurados", 0), fmt(r.get("promedio_jurados")),
                        r.get("votos_publico", 0), fmt(r.get("promedio_publico"))] +
                       [fmt(r["por_criterio"].get(c["id"])) for c in crit])
        w.writerow([])
        w.writerow(["DETALLE DE CADA VOTO (AGRUPADO POR PROYECTO)"])
        w.writerow(["Proyecto", "Rol", "Votante"] + [c["nombre"] for c in crit] +
                   ["Promedio de este voto", "Comentario", "Fecha"])
        votos_ord = sorted(
            D["votos"],
            key=lambda v: (
                orden_proy.get(v["proyecto"], 999),
                0 if D["votantes"].get(v["votante"], {}).get("rol") == "jurado" else 1,
                v["fecha"],
            ),
        )
        for v in votos_ord:
            rol_txt = "Jurado" if D["votantes"].get(v["votante"], {}).get("rol") == "jurado" else "Público"
            prom_voto = sum(v["puntajes"].values()) / len(v["puntajes"]) if v["puntajes"] else None
            w.writerow([nproy.get(v["proyecto"], "?"), rol_txt, nombres.get(v["votante"], "?")] +
                       [v["puntajes"].get(c["id"], "") for c in crit] +
                       [fmt(prom_voto), v["comentario"],
                        time.strftime("%Y-%m-%d %H:%M", time.localtime(v["fecha"]))])
        nombre = "resultados-" + time.strftime("%Y%m%d-%H%M") + ".csv"
        self.enviar("\ufeff" + buf.getvalue(), "text/csv; charset=utf-8",
                    extra={"Content-Disposition": f'attachment; filename="{nombre}"'})


class Servidor(ThreadingHTTPServer):
    """Escucha en IPv4 e IPv6 a la vez (evita demoras con 'localhost' en Windows)."""
    daemon_threads = True
    address_family = socket.AF_INET6

    def server_bind(self):
        try:
            self.socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
        except (AttributeError, OSError):
            pass
        super().server_bind()


def crear_servidor():
    if os.environ.get("PORT"):  # entorno en la nube (Render, Railway, etc.)
        ThreadingHTTPServer.daemon_threads = True
        return ThreadingHTTPServer(("0.0.0.0", PUERTO), Manejador)
    try:
        return Servidor(("::", PUERTO), Manejador)
    except OSError as e:
        if getattr(e, "winerror", None) == 10048 or e.errno in (48, 98):
            raise
        ThreadingHTTPServer.daemon_threads = True
        return ThreadingHTTPServer(("0.0.0.0", PUERTO), Manejador)  # sin IPv6


def main():
    with LOCK:
        guardar()
    try:
        srv = crear_servidor()
    except OSError:
        print(f"\n  El puerto {PUERTO} está ocupado. Prueba:  python servidor.py 8080\n")
        sys.exit(1)
    ip = ip_local()
    print("\n  ==============================================")
    print("   CALIFICA - votación en vivo  (Ctrl+C = salir)")
    print("  ==============================================")
    print(f"   Enlace para votar (mismo Wi-Fi):  http://{ip}:{PUERTO}/")
    print(f"   Panel del organizador:            http://localhost:{PUERTO}/admin")
    print(f"   Pantalla para proyector:          http://localhost:{PUERTO}/pantalla")
    print(f"   PIN del organizador:              {D['pin']}", flush=True)
    print("  ==============================================\n", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("  Servidor detenido. Los datos quedaron en datos.json")


if __name__ == "__main__":
    main()
