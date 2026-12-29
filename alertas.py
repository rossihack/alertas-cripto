import json, os, re, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET

MONEDAS = {"ETH": ("ETHEUR", "Ethereum"), "XRP": ("XRPEUR", "XRP Ripple"),
           "PEPE": ("PEPEEUR", "PEPE coin"), "Cardano": ("ADAEUR", "Cardano ADA"),
           "Bitcoin": ("XBTEUR", "Bitcoin"), "Solana": ("SOLEUR", "Solana crypto"),
           "Dogecoin": ("XDGEUR", "Dogecoin"), "Chainlink": ("LINKEUR", "Chainlink LINK"),
           "Avalanche": ("AVAXEUR", "Avalanche AVAX"), "Sui": ("SUIEUR", "Sui crypto")}

# Palabras que debe llevar el titular. (?i:...) ignora mayúsculas; el resto las exige.
MENCIONES = {"ETH": r"(?i:ethereum|ether)|ETH", "XRP": r"(?i:xrp|ripple)",
             "PEPE": r"PEPE|Pepe", "Cardano": r"(?i:cardano)|ADA",
             "Bitcoin": r"(?i:bitcoin)|BTC", "Solana": r"(?i:solana)|SOL",
             "Dogecoin": r"(?i:dogecoin)|DOGE", "Chainlink": r"(?i:chainlink)|LINK",
             "Avalanche": r"(?i:avalanche)|AVAX", "Sui": r"SUI|Sui"}

FUENTES = ("diariobitcoin", "tradingview", "cointelegraph", "coindesk", "beincrypto", "criptonoticias")


def bajar(url, datos=None):
    pet = urllib.request.Request(url, datos, {"User-Agent": "alertas"})
    with urllib.request.urlopen(pet, timeout=30) as r:
        return r.read()


def velas(par):
    """Devuelve (hora, precio). La última vela es la que está en curso."""
    d = json.loads(bajar(f"https://api.kraken.com/0/public/OHLC?pair={par}&interval=60"))
    if d["error"]:
        raise RuntimeError(d["error"])
    v = next(v for k, v in d["result"].items() if k != "last")
    return [(int(x[0]), float(x[4])) for x in v]


def menciona(nombre, titular):
    texto = titular.rsplit(" - ", 1)[0]  # sin el nombre del medio
    return re.search(rf"\b(?:{MENCIONES[nombre]})\b", texto) is not None


def titulares(nombre, busqueda):
    try:
        q = urllib.parse.quote(busqueda + " when:1d")
        xml = bajar(f"https://news.google.com/rss/search?q={q}&hl=es&gl=ES&ceid=ES:es")
        for i in ET.fromstring(xml).iter("item"):
            fuente = i.findtext("source", "").lower()
            t = i.findtext("title", "")
            if any(f in fuente for f in FUENTES) and "Tipo de cambio" not in t and menciona(nombre, t):
                return [t]
        return ["Sin noticias relevantes"]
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


def senales(c):
    antes, ahora = rsi(c[:-1]), rsi(c)
    dif_antes = media(c[:-1], 20) - media(c[:-1], 50)
    dif = media(c, 20) - media(c, 50)
    s = []
    if antes >= 30 > ahora:
        s.append(("RSI bajo 30", 1))
    if antes <= 70 < ahora:
        s.append(("RSI sobre 70", -1))
    if dif_antes <= 0 < dif:
        s.append(("la media 20 cruza arriba la de 50", 1))
    if dif_antes >= 0 > dif:
        s.append(("la media 20 cruza abajo la de 50", -1))
    return s


prueba = os.environ.get("PRUEBA") == "true"
ahora_t = int(time.time())
try:
    with open("alertas.json") as f:
        estado = json.load(f)
except (FileNotFoundError, ValueError):
    estado = {}
enviadas = {k: t for k, t in estado.get("enviadas", {}).items() if ahora_t - t < 86400}

avisos, fallos = [], []
for nombre, (par, busqueda) in MONEDAS.items():
    try:
        v = velas(par)
        c = [p for _, p in v]
        nuevas = {}
        # Última vela cerrada y vela en curso: así no se escapa nada
        for fin in (len(v) - 1, len(v)):
            for texto, voto in senales(c[:fin]):
                clave = f"{nombre}|{v[fin - 1][0]}|{texto}"
                if clave not in enviadas:
                    nuevas[texto] = voto
                    enviadas[clave] = ahora_t
        if nuevas or prueba:
            voto = sum(nuevas.values())
            veredicto = "🟢 COMPRAR" if voto > 0 else "🔴 VENDER" if voto < 0 else "⚪ ESPERAR"
            precio = f"{c[-1]:.10f}".rstrip("0")
            texto = f"{nombre}: {veredicto}\n{precio} € (RSI {rsi(c):.0f}) " + ", ".join(nuevas)
            avisos.append(texto + "".join("\n📰 " + t for t in titulares(nombre, busqueda)))
    except Exception as e:
        fallos.append(f"{nombre}: {e}")

# "Sin novedades" como mucho una vez por hora
if not avisos and not fallos and ahora_t // 3600 > estado.get("ultimo", 0) // 3600:
    avisos.append("😴 Sin novedades")
if avisos:
    cuerpo = urllib.parse.urlencode({"chat_id": os.environ["CHAT_ID"], "text": "\n\n".join(avisos)[:4000]})
    bajar(f"https://api.telegram.org/bot{os.environ['TELEGRAM_TOKEN']}/sendMessage", cuerpo.encode())
    with open("alertas.json", "w") as f:
        json.dump({"ultimo": ahora_t, "enviadas": enviadas}, f)
if fallos:
    raise SystemExit("Fallos: " + "; ".join(fallos))
