import json, os, urllib.parse, urllib.request

MONEDAS = {"ETH": "ETHEUR", "XRP": "XRPEUR", "PEPE": "PEPEEUR", "Cardano": "ADAEUR"}


def cierres(par):
    url = f"https://api.kraken.com/0/public/OHLC?pair={par}&interval=240"
    with urllib.request.urlopen(url, timeout=30) as r:
        datos = json.load(r)
    if datos["error"]:
        raise RuntimeError(datos["error"])
    velas = next(v for k, v in datos["result"].items() if k != "last")
    return [float(v[4]) for v in velas[:-1]]  # sin la vela sin cerrar


def rsi(c, n=14):
    sube = baja = 0
    for i in range(1, len(c)):
        d = c[i] - c[i - 1]
        peso = min(i, n)
        sube += (max(d, 0) - sube) / peso
        baja += (max(-d, 0) - baja) / peso
    return 100 if baja == 0 else 100 - 100 / (1 + sube / baja)


def media(c, n):
    return sum(c[-n:]) / n


def enviar(texto):
    url = f"https://api.telegram.org/bot{os.environ['TELEGRAM_TOKEN']}/sendMessage"
    cuerpo = urllib.parse.urlencode({"chat_id": os.environ["CHAT_ID"], "text": texto})
    urllib.request.urlopen(url, cuerpo.encode(), timeout=30).close()


prueba = os.environ.get("PRUEBA") == "true"
mensajes, fallos = [], []
for nombre, par in MONEDAS.items():
    try:
        c = cierres(par)
        antes, ahora = rsi(c[:-1]), rsi(c)
        dif_antes = media(c[:-1], 20) - media(c[:-1], 50)
        dif = media(c, 20) - media(c, 50)
        señales = []
        if antes >= 30 > ahora:
            señales.append("🟢 RSI bajo 30: posible zona de compra")
        if antes <= 70 < ahora:
            señales.append("🔴 RSI sobre 70: posible zona de venta")
        if dif_antes <= 0 < dif:
            señales.append("🟢 La media de 20 cruza hacia arriba la de 50")
        if dif_antes >= 0 > dif:
            señales.append("🔴 La media de 20 cruza hacia abajo la de 50")
        if señales or prueba:
            mensajes.append(f"{nombre}: {c[-1]:.8g} € (RSI {ahora:.0f})\n" + "\n".join(señales))
    except Exception as e:
        fallos.append(f"{nombre}: {e}")

if mensajes:
    enviar("\n\n".join(mensajes))
if fallos:
    raise SystemExit("Fallos: " + "; ".join(fallos))
