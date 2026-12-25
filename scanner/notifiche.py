"""Notifiche sul telefono (Web Push, RFC 8291 e 8292), in più rispetto a Telegram.
La chiave del server si ricava da TG_TOKEN, che esiste solo nei segreti di GitHub: nessun segreto nuovo, niente chiavi private nel cloud.
Il testo è cifrato per il telefono: il servizio di consegna (Google, Mozilla, Apple) non lo legge. Nei registri pubblici solo conteggi."""
import base64, json, os, re, struct, sys, time, urllib.error, urllib.request
from datetime import datetime, timezone
from urllib.parse import urlsplit

SITO = "https://datavision-it.github.io/radar/"
HOST_OK = re.compile(r"^(fcm\.googleapis\.com|([a-z0-9-]+\.)*push\.services\.mozilla\.com|([a-z0-9-]+\.)*notify\.windows\.com|web\.push\.apple\.com)$")
N = 0xffffffff00000000ffffffffffffffffbce6faada7179e84f3b9cac2fc632551
b64 = lambda b: base64.urlsafe_b64encode(b).rstrip(b"=").decode()
def unb64(s): s = str(s); return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))

def _hkdf(salt, ikm, info, n):
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    return HKDF(algorithm=hashes.SHA256(), length=n, salt=salt, info=info).derive(ikm)

def _pub(k):
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    return k.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)

def chiave(seme=None):
    """Chiave P-256 ricavata dal segreto: sempre la stessa finché il segreto non cambia."""
    from cryptography.hazmat.primitives.asymmetric import ec
    seme = (seme if seme is not None else os.getenv("TG_TOKEN") or "").strip()
    if len(seme) < 20: return None
    return ec.derive_private_key(int.from_bytes(_hkdf(b"tradingradar", seme.encode(), b"vapid p-256 v1", 48), "big") % (N - 1) + 1, ec.SECP256R1())

def cifra(testo, p256dh, auth, eph=None, salt=None):
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    ua, au = unb64(p256dh), unb64(auth)
    if len(ua) != 65 or len(au) != 16: raise ValueError("iscrizione non valida")
    eph = eph or ec.generate_private_key(ec.SECP256R1()); salt = salt or os.urandom(16); mio = _pub(eph)
    z = eph.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), ua))
    ikm = _hkdf(au, z, b"WebPush: info\0" + ua + mio, 32)
    cek, nonce = _hkdf(salt, ikm, b"Content-Encoding: aes128gcm\0", 16), _hkdf(salt, ikm, b"Content-Encoding: nonce\0", 12)
    return salt + struct.pack(">IB", 4096, 65) + mio + AESGCM(cek).encrypt(nonce, testo + b"\x02", None)

def gettone(k, endpoint, ora=None):
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
    u = urlsplit(endpoint); j = lambda o: b64(json.dumps(o, separators=(",", ":")).encode())
    h = j({"typ": "JWT", "alg": "ES256"}) + "." + j({"aud": f"{u.scheme}://{u.netloc}", "exp": int(ora or time.time()) + 6 * 3600, "sub": SITO})
    r, s = decode_dss_signature(k.sign(h.encode(), ec.ECDSA(hashes.SHA256())))
    return h + "." + b64(r.to_bytes(32, "big") + s.to_bytes(32, "big"))

def valida(d):
    try:
        u = urlsplit(d["e"]); return u.scheme == "https" and u.port in (None, 443) and not u.username and bool(HOST_OK.match(u.hostname or "")) and len(d["e"]) < 1000 and len(unb64(d["p"])) == 65 and len(unb64(d["a"])) == 16
    except Exception: return False

class _Fermo(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k): return None

def spedisci(k, d, msg):
    """Codice HTTP della consegna: 201 = accettata, 404 e 410 = il telefono non è più iscritto."""
    body = cifra(json.dumps(msg, ensure_ascii=False, separators=(",", ":")).encode(), d["p"], d["a"])
    req = urllib.request.Request(d["e"], data=body, method="POST", headers={"Authorization": f"vapid t={gettone(k, d['e'])}, k={b64(_pub(k))}",
          "Content-Encoding": "aes128gcm", "Content-Type": "application/octet-stream", "TTL": "14400", "Urgency": "high"})
    try:
        with urllib.request.build_opener(_Fermo).open(req, timeout=15) as r: return r.status
    except urllib.error.HTTPError as e: return e.code

def taglia(s, n):
    s = s.strip(); return s if len(s) <= n else s[:n].rsplit(" ", 1)[0].rstrip(" ,;:-") + "…"

TITOLI = {"uscite": "Da controllare oggi", "novita": "Novità dal Radar", "mattina": "Il riepilogo delle 8", "andamento": "Andamento dei tuoi titoli"}
TK = r"(\^?[A-Z0-9][A-Z0-9.\-]{0,11})"
def messaggi(testo, tipo):
    """Dal testo degli avvisi alle notifiche: una per evento per stop, target e livelli; una sola, accorciata, per i riepiloghi."""
    B = [b.strip() for b in testo.split("\n\n") if b.strip()]
    if B and B[0].startswith("TradingRadar") and "\n" not in B[0]: B = B[1:]
    if not B: return []
    if tipo != "rapido": return [{"t": TITOLI.get(tipo, "TradingRadar"), "b": taglia("\n".join(B), 700), "g": tipo or "avviso", "i": "riepilogo", "c": tipo}]
    out = []
    for b in B[:6]:
        m = re.match(r"^(STOP|TARGET) raggiunto su " + TK, b) or re.match(r"^()" + TK + r" (?:in watchlist|sale|scende)", b); a, c = (b.split(": ", 1) + [""])[:2]
        o = {"t": taglia(a, 70), "b": taglia(c or b, 400), "g": taglia(a, 60)}
        if not c: o["t"] = "TradingRadar"
        if m: o["k"] = m.group(2); o["i"] = {"STOP": "stop", "TARGET": "target"}.get(m.group(1), "su" if f"{m.group(2)} sale" in a else "giu" if f"{m.group(2)} scende" in a else "livello")
        o["c"] = "pos" if m and m.group(1) else "liv"
        out.append(o)
    if len(B) > 6: out[-1]["b"] += f"\nE altri {len(B) - 6} avvisi: li trovi su Telegram."
    return out

def scelti(msgs, off):
    """Toglie i tipi spenti nell'app: pos, liv, andamento, uscite, novita, mattina."""
    off = {str(x) for x in off} if isinstance(off, list) else set()
    return [{k: v for k, v in m.items() if k != "c"} for m in msgs if m.get("c") not in off]

def invia(msgs, disp, spedire=spedisci, k=None):
    """Manda ogni messaggio a ogni telefono. Torna (consegnati, telefoni da togliere). Un errore non ferma gli altri."""
    k = k or chiave(); ok, via = {}, set()
    if not k: return ok, via
    for i, d in disp.items():
        if not valida(d): continue
        for m in msgs:
            try: c = spedire(k, d, m)
            except Exception as e: print(f"[notifiche] invio non riuscito: {type(e).__name__}", file=sys.stderr); break
            if c in (404, 410): via.add(i); break
            if 200 <= c < 300: ok[i] = ok.get(i, 0) + 1
            else: print(f"[notifiche] risposta {c}", file=sys.stderr); break
    return ok, via

def giro(srv, disp, spedire=spedisci, k=None, now=None):
    """Pubblica la chiave per l'app e manda la conferma ai telefoni nuovi. Torna (documento, cambiato, da togliere)."""
    k = k or chiave(); srv = dict(srv or {}); now = now or datetime.now(timezone.utc)
    if not k: return srv, False, set()
    pub = b64(_pub(k)); fatti = {i: v for i, v in (srv.get("ok") or {}).items() if i in disp} if srv.get("k") == pub else {}
    segno = lambda d: str(d.get("e", ""))[-24:]
    nuovi = {i: d for i, d in disp.items() if d.get("k") == pub and (fatti.get(i) or {}).get("s") != segno(d)}
    ok, via = invia([{"t": "Notifiche attive", "b": "Da adesso gli avvisi di TradingRadar arrivano anche qui.", "g": "prova"}], nuovi, spedire, k) if nuovi else ({}, set())
    for i in ok: fatti[i] = {"s": segno(disp[i]), "at": now.isoformat()}
    nuovo = {"k": pub, "ok": {i: v for i, v in fatti.items() if i not in via}}
    return nuovo, nuovo != {"k": srv.get("k"), "ok": srv.get("ok")}, via
