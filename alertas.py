import json, os, urllib.parse, urllib.request
import xml.etree.ElementTree as ET

MONEDAS = {"ETH": ("ETHEUR", "Ethereum"), "XRP": ("XRPEUR", "XRP Ripple"),
           "PEPE": ("PEPEEUR", "PEPE coin"), "Cardano": ("ADAEUR", "Cardano ADA"),
           "Bitcoin": ("XBTEUR", "Bitcoin"), "Solana": ("SOLEUR", "Solana crypto"),
           "Dogecoin": ("XDGEUR", "Dogecoin"), "Chainlink": ("LINKEUR", "Chainlink LINK"),
           "Avalanche": ("AVAXEUR", "Avalanche AVAX"), "Sui": ("SUIEUR", "Sui crypto")}

FUENTES = ("diariobitcoin", "tradingview", "cointelegraph", "coindesk", "beincrypto", "criptonoticias")
def bajar(url, datos=None):
    pet = urllib.request.Request(url, datos, {"User-Agent": "alertas"})
    with urllib.request.urlopen(pet, timeout=30) as r:
        return r.read()


def cierres(par):
    d = json.loads(bajar(f"https://api.kraken.com/0/public/OHLC?pair={par}&interval=60"))
    if d["error"]:
        raise RuntimeError(d["error"])
    velas = next(v for k, v in d["result"].items() if k != "last")
    return [float(v[4]) for v in velas[:-1]]


def titulares(busqueda):
    try:
        q = urllib.parse.quote(busqueda + " when:1d")
        xml = bajar(f"https://news.google.com/rss/search?q={q}&hl=es&gl=ES&ceid=ES:es")
        return [t for i in ET.fromstring(xml).iter("item") if any(f in i.findtext("source", "").lower() for f in FUENTES) and "Tipo de cambio" not in (t := i.findtext("title"))][:1]
    except Exception:
        return []


def rsi(c, n=14):
    sube = baja = 0
    for i in range(1, len(c)):
        d = c[i] - c[i - 1]
        p = min(i, n)
        sube += (max(d, 0) - sube) / p
        baja += (max(-d, 0) - baja) / p
    return 100 if baja == 0 else 100 - 100 / (1 + sube / baja)


def media(c, n):
    return sum(c[-n:]) / n


prueba = os.environ.get("PRUEBA") == "true"
avisos, fallos = [], []
for nombre, (par, busqueda) in MONEDAS.items():
    try:
        c = cierres(par)
        antes, ahora = rsi(c[:-1]), rsi(c)
        dif_antes = media(c[:-1], 20) - media(c[:-1], 50)
        dif = media(c, 20) - media(c, 50)
        s, voto = [], 0
        if antes >= 30 > ahora:
            s.append("RSI bajo 30")
            voto += 1
        if antes <= 70 < ahora:
            s.append("RSI sobre 70")
            voto -= 1
        if dif_antes <= 0 < dif:
            s.append("la media 20 cruza arriba la de 50")
            voto += 1
        if dif_antes >= 0 > dif:
            s.append("la media 20 cruza abajo la de 50")
            voto -= 1
        if s or prueba:
            veredicto = "🟢 COMPRAR" if voto > 0 else "🔴 VENDER" if voto < 0 else "⚪ ESPERAR"
            precio = f"{c[-1]:.10f}".rstrip("0")
            texto = f"{nombre}: {veredicto}\n{precio} € (RSI {ahora:.0f}) " + ", ".join(s)
            avisos.append(texto + "".join("\n📰 " + t for t in titulares(busqueda)))
    except Exception as e:
        fallos.append(f"{nombre}: {e}")
if not avisos and not fallos:
    avisos.append("😴 Sin novedades")
if avisos:
    cuerpo = urllib.parse.urlencode({"chat_id": os.environ["CHAT_ID"], "text": "\n\n".join(avisos)[:4000]})
    bajar(f"https://api.telegram.org/bot{os.environ['TELEGRAM_TOKEN']}/sendMessage", cuerpo.encode())
if fallos:
    raise SystemExit("Fallos: " + "; ".join(fallos))
