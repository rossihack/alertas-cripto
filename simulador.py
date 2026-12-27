import json, os, urllib.parse, urllib.request

MONEDAS = {"ETH": "ETHEUR", "XRP": "XRPEUR", "PEPE": "PEPEEUR", "Cardano": "ADAEUR", "Bitcoin": "XBTEUR", "Solana": "SOLEUR", "Dogecoin": "XDGEUR", "Chainlink": "LINKEUR", "Avalanche": "AVAXEUR", "Sui": "SUIEUR"}
INTERVALO, DINERO, COMISION = 60, 100, 0.004


def cierres(par):
    url = f"https://api.kraken.com/0/public/OHLC?pair={par}&interval={INTERVALO}"
    with urllib.request.urlopen(url, timeout=30) as r:
         d = json.load(r)
    if d["error"]:
        raise RuntimeError(d["error"])
    velas = next(v for k, v in d["result"].items() if k != "last")
    return [float(v[4]) for v in velas[:-1]]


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


try:
    with open("simulador.json") as f:
        estado = json.load(f)
except FileNotFoundError:
    estado = {}

avisos, total = [], 0
for nombre, par in MONEDAS.items():
    c = cierres(par)
    precio, antes, ahora = c[-1], rsi(c[:-1]), rsi(c)
    voto = (antes >= 30 > ahora) - (antes <= 70 < ahora)
    voto += (dif(c[:-1]) <= 0 < dif(c)) - (dif(c[:-1]) >= 0 > dif(c))
    m = estado.setdefault(nombre, {"unidades": 0, "resultado": 0})
    if voto > 0 and not m["unidades"]:
        m["unidades"] = DINERO * (1 - COMISION) / precio
        avisos.append(f"🧪 Compra simulada de {nombre}: {DINERO} €")
    elif voto < 0 and m["unidades"]:
        cobro = m["unidades"] * precio * (1 - COMISION)
        m["resultado"] += cobro - DINERO
        m["unidades"] = 0
        avisos.append(f"🧪 Venta simulada de {nombre}: {cobro - DINERO:+.2f} €")
    abierto = m["unidades"] * precio * (1 - COMISION) - DINERO if m["unidades"] else 0
    total += m["resultado"] + abierto

with open("simulador.json", "w") as f:
    json.dump(estado, f)

if avisos or os.environ.get("PRUEBA") == "true":
    texto = "\n".join(avisos + [f"Balance del simulador: {total:+.2f} €"])
    cuerpo = urllib.parse.urlencode({"chat_id": os.environ["CHAT_ID"], "text": texto})
    url = f"https://api.telegram.org/bot{os.environ['TELEGRAM_TOKEN']}/sendMessage"
    urllib.request.urlopen(url, cuerpo.encode(), timeout=30).close()
