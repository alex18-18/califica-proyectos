import json, urllib.request, http.cookiejar, sys
B = "http://localhost:8765"
pin = json.load(open(r"c:\Calificacion de proyectos gco\src\datos.json", encoding="utf-8"))["pin"]
cj = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))

def call(path, data=None, opener=None):
    o = opener or urllib.request.build_opener()
    req = urllib.request.Request(B + path, data=json.dumps(data).encode() if data is not None else None,
                                 headers={"Content-Type": "application/json"})
    try:
        r = o.open(req); return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()

def j(x): return json.loads(x[1])
ok = lambda c, m: print(("OK  " if c else "FAIL") + " " + m) or (c or sys.exit(1))

ok(call("/api/admin/estado")[0] == 401, "admin protegido")
ok(call("/api/admin/login", {"pin": "xxxx"}, op)[0] == 401, "PIN incorrecto rechazado")
ok(call("/api/admin/login", {"pin": pin}, op)[0] == 200, "login")
call("/api/admin/reiniciar", {"que": "todo"}, op)
call("/api/admin/proyecto", {"nombre": "App de reciclaje", "equipo": "Ana, Luis"}, op)
call("/api/admin/proyecto", {"nombre": "Robot seguidor", "equipo": "Equipo 2"}, op)
E = j(call("/api/admin/estado", opener=op)); p1, p2 = [p["id"] for p in E["proyectos"]]
crit = [c["id"] for c in E["config"]["criterios"]]
t1 = j(call("/api/unirse", {"nombre": "María López"}))["token"]
ok(call("/api/unirse", {"nombre": "maria  lopez"})[0] == 409, "nombre duplicado (sin tildes/mayúsculas) bloqueado")
ok(j(call("/api/unirse", {"nombre": "otro", "token": t1}))["token"] == t1, "re-ingreso con mismo token")
t2 = j(call("/api/unirse", {"nombre": "Pedro"}))["token"]
pts = {c: 5 for c in crit}
ok(call("/api/votar", {"token": t1, "proyecto": p1, "puntajes": pts})[0] == 409, "no vota si está pendiente")
call("/api/admin/estado", {"id": p1, "estado": "abierto", "exclusivo": True}, op)
ok(call("/api/votar", {"token": t1, "proyecto": p1, "puntajes": {crit[0]: 5}})[0] == 400, "faltan criterios")
ok(call("/api/votar", {"token": t1, "proyecto": p1, "puntajes": {c: 9 for c in crit}})[0] == 400, "fuera de rango")
ok(call("/api/votar", {"token": t1, "proyecto": p1, "puntajes": pts, "comentario": "Muy bien"})[0] == 200, "voto válido")
ok(call("/api/votar", {"token": t1, "proyecto": p1, "puntajes": pts})[0] == 409, "segundo voto bloqueado")
ok(call("/api/votar", {"token": "falso", "proyecto": p1, "puntajes": pts})[0] == 401, "token falso rechazado")
call("/api/votar", {"token": t2, "proyecto": p1, "puntajes": {c: 3 for c in crit}})
call("/api/admin/estado", {"id": p2, "estado": "abierto", "exclusivo": True}, op)
E = j(call("/api/admin/estado", opener=op))
ok([p["estado"] for p in E["proyectos"]] == ["cerrado", "abierto"], "abrir uno cierra el anterior")
ok(E["ranking"][0]["promedio"] == 4.0 and E["ranking"][0]["votos"] == 2, "promedio = 4.0")
ok(call("/api/admin/config", {"escala": 10}, op)[0] == 409, "no cambia escala con votos")
s = j(call("/api/estado?t=" + t1)); ok(s["proyectos"][0]["votado"] and not s["proyectos"][1]["votado"], "estado del votante")
call("/api/admin/config", {"mostrar_resultados": True}, op)
P = j(call("/api/pantalla")); ok(P["participantes"] == 2 and P["ranking"], "pantalla en vivo + ranking")
c = call("/api/admin/exportar.csv", opener=op); ok(c[0] == 200 and "App de reciclaje" in c[1].decode("utf-8-sig"), "export CSV")
q = call("/api/qr?d=http://x"); ok(q[0] == 200 and b"<svg" in q[1], "QR svg")
for r in ["/", "/admin", "/pantalla", "/estilos.css"]:
    ok(call(r)[0] == 200, "página " + r)
ok(call("/../servidor.py")[0] == 404, "sin acceso a archivos fuera de static")
call("/api/admin/reiniciar", {"que": "todo"}, op)
print("TODO OK")
