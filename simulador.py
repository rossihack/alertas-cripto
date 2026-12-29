import json, os, time, urllib.parse, urllib.request

MONEDAS = {"ETH": "ETHEUR", "XRP": "XRPEUR", "PEPE": "PEPEEUR", "Cardano": "ADAEUR", "Bitcoin": "XBTEUR", "Solana": "SOLEUR", "Dogecoin": "XDGEUR", "Chainlink": "LINKEUR", "Avalanche": "AVAXEUR", "Sui": "SUIEUR"}
INTERVALO, DINERO, COMISION = 60, 100, 0.004
STOP_LOSS = 0.05


def velas(par):
    url = f"https://api.kraken.com/0/public/OHLC?pair={par}&interval={INTERVALO}"
    with urllib.request.urlopen(url, timeout=30) as r:
        d = json.load(r)
    if d["error"]:
        raise RuntimeError(d["error"])
    v = next(v for k, v in d["result"].items() if k != "last")
    return [(int(x[0]), float(x[4])) for x in v]


def rsi(c, n=14):
    sube = baja = 0
    for i in range(1, len(c)):
        d = c[i] - c[i - 1]
        p = min(i, n)
        sube += (max(d, 0) - sube) / p
        baja += (max(-d, 0) - baja) / p
    return 100 if baja == 0 else 100 - 100 / (1 + sube / baja)


def dif(c):
    return sum(c[-20:]) / 20 - sum(c[-50:]) / 50


def votar(c):
    antes, ahora = rsi(c[:-1]), rsi(c)
    voto = (antes >= 30 > ahora) - (antes <= 70 < ahora)
    return voto + (dif(c[:-1]) <= 0 < dif(c)) - (dif(c[:-1]) >= 0 > dif(c))


try:
    with open("simulador.json") as f:
        estado = json.load(f)
except FileNotFoundError:
    estado = {}

avisos, fallos, total = [], [], 0
for nombre, par in MONEDAS.items():
    m = estado.setdefault(nombre, {"unidades": 0, "resultado": 0})
    try:
        v = velas(par)
    except Exception as e:
        fallos.append(f"{nombre}: {e}")
        total += m["resultado"]
        continue
    c = [p for _, p in v]
    precio, hora = c[-1], v[-1][0]
    # Señal más reciente: la vela en curso o, si no hay, la última cerrada
    voto, vela = votar(c), hora
    if not voto:
        voto, vela = votar(c[:-1]), v[-2][0]
    nueva = vela > m.get("vela", 0)
    entrada = DINERO * (1 - COMISION) / m["unidades"] if m["unidades"] else 0
    stop = bool(m["unidades"]) and precio <= entrada * (1 - STOP_LOSS)
    if voto > 0 and nueva and not m["unidades"]:
        m["unidades"] = DINERO * (1 - COMISION) / precio
        m["vela"] = vela
        avisos.append(f"🧪 Compra simulada de {nombre}: {DINERO} €")
                estado.setdefault("_historial", []).append({"t": int(time.time()), "moneda": nombre, "tipo": "compra", "precio": precio})
    elif m["unidades"] and (stop or (voto < 0 and nueva)):
        cobro = m["unidades"] * precio * (1 - COMISION)
        m["resultado"] += cobro - DINERO
        m["unidades"] = 0
        m["vela"] = hora
        motivo = " (stop-loss)" if stop else ""
        avisos.append(f"🧪 Venta simulada de {nombre}{motivo}: {cobro - DINERO:+.2f} €")
                estado.setdefault("_historial", []).append({"t": int(time.time()), "moneda": nombre, "tipo": "venta", "precio": precio, "ganancia": round(cobro - DINERO, 2)})
    abierto = m["unidades"] * precio * (1 - COMISION) - DINERO if m["unidades"] else 0
    total += m["resultado"] + abierto
    m["precio"] = precio
with open("simulador.json", "w") as f:
    json.dump(estado, f)

if avisos or os.environ.get("PRUEBA") == "true":
    texto = "\n".join(avisos + [f"Balance del simulador: {total:+.2f} €"])
    cuerpo = urllib.parse.urlencode({"chat_id": os.environ["CHAT_ID"], "text": texto})
    url = f"https://api.telegram.org/bot{os.environ['TELEGRAM_TOKEN']}/sendMessage"
    urllib.request.urlopen(url, cuerpo.encode(), timeout=30).close()
if fallos:
    raise SystemExit("Fallos: " + "; ".join(fallos))
