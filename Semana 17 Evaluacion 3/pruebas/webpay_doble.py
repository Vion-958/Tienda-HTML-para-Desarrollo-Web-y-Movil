"""Doble de prueba de Webpay Plus (API REST v1.2), escrito desde la documentacion publica de Transbank.
Solo sirve para probar el cableado sin internet: no demuestra interoperabilidad con Transbank.
Uso: python -m uvicorn webpay_doble:app --port 9310  (desde la carpeta pruebas)"""

import html
import os
import secrets

from fastapi import FastAPI, Form, Header, HTTPException, Request
from fastapi.responses import HTMLResponse

CODIGO = "597055555532"
LLAVE = "579B532A7440BB0C9079DED94D31EA1615BACEB56610332264630D42D0A36B1C"
RUTA = "/rswebpaytransaction/api/webpay/v1.2/transactions"
BASE = os.getenv("WEBPAY_DOBLE_URL", "http://127.0.0.1:9310")

app = FastAPI(title="Doble de Webpay Plus")
TRANSACCIONES: dict[str, dict] = {}


def _credenciales(cid: str, llave: str):
    if cid != CODIGO or llave != LLAVE:
        raise HTTPException(status_code=401, detail={"error_message": "Not Authorized"})


@app.post(RUTA)
async def crear(request: Request, tbk_api_key_id: str = Header(""), tbk_api_key_secret: str = Header("")):
    _credenciales(tbk_api_key_id, tbk_api_key_secret)
    d = await request.json()
    if not (d.get("buy_order") and len(d["buy_order"]) <= 26 and d.get("session_id") and int(d.get("amount", 0)) > 0
            and d.get("return_url")):
        raise HTTPException(status_code=422, detail={"error_message": "Invalid value for parameter"})
    token = secrets.token_hex(32)
    TRANSACCIONES[token] = {**d, "estado": "INITIALIZED", "decision": None, "confirmada": False}
    return {"token": token, "url": f"{BASE}/webpayserver/initTransaction"}


@app.post("/webpayserver/initTransaction", response_class=HTMLResponse)
def formulario(token_ws: str = Form(...)):
    t = TRANSACCIONES.get(token_ws)
    if not t:
        return HTMLResponse("<p>Transacci\u00f3n inv\u00e1lida</p>", status_code=400)
    tk = html.escape(token_ws)
    return f"""<!doctype html><html lang="es"><meta charset="utf-8"><title>Webpay (doble de prueba)</title>
<body><p id="aviso">DOBLE DE PRUEBA DE WEBPAY \u2014 no es Transbank</p><p>Monto: ${t['amount']}</p>
<form method="post" action="/webpayserver/decidir"><input type="hidden" name="token_ws" value="{tk}">
<button id="aprobar" name="accion" value="aprobar">Aprobar</button>
<button id="rechazar" name="accion" value="rechazar">Rechazar</button>
<button id="anular" name="accion" value="anular">Anular compra</button></form></body></html>"""


@app.post("/webpayserver/decidir", response_class=HTMLResponse)
def decidir(token_ws: str = Form(...), accion: str = Form(...)):
    t = TRANSACCIONES[token_ws]
    t["decision"] = accion
    if accion == "anular":
        campos = {"TBK_TOKEN": token_ws, "TBK_ORDEN_COMPRA": t["buy_order"], "TBK_ID_SESION": t["session_id"]}
    else:
        campos = {"token_ws": token_ws}
    ocultos = "".join(f'<input type="hidden" name="{k}" value="{html.escape(v)}">' for k, v in campos.items())
    return f"""<!doctype html><html><body onload="document.forms[0].submit()">
<form method="post" action="{html.escape(t['return_url'])}">{ocultos}</form></body></html>"""


def _estado(token: str) -> dict:
    t = TRANSACCIONES[token]
    ok = t["decision"] == "aprobar"
    return {"vci": "TSY" if ok else "TSN", "amount": int(t["amount"]), "status": "AUTHORIZED" if ok else "FAILED",
            "buy_order": t["buy_order"], "session_id": t["session_id"], "card_detail": {"card_number": "6623"},
            "accounting_date": "1129", "transaction_date": "2026-11-29T22:00:00.000Z",
            "authorization_code": "1213" if ok else "000000", "payment_type_code": "VN",
            "response_code": 0 if ok else -1, "installments_number": 0}


@app.put(RUTA + "/{token}")
def confirmar(token: str, tbk_api_key_id: str = Header(""), tbk_api_key_secret: str = Header("")):
    _credenciales(tbk_api_key_id, tbk_api_key_secret)
    t = TRANSACCIONES.get(token)
    if not t or not t["decision"] or t["decision"] == "anular":
        raise HTTPException(status_code=422, detail={"error_message": "Invalid status 0 for transaction while authorizing"})
    if t["confirmada"]:
        raise HTTPException(status_code=422, detail={"error_message": "Invalid status 2 for transaction while authorizing"})
    t["confirmada"] = True
    return _estado(token)


@app.get(RUTA + "/{token}")
def consultar(token: str, tbk_api_key_id: str = Header(""), tbk_api_key_secret: str = Header("")):
    _credenciales(tbk_api_key_id, tbk_api_key_secret)
    if token not in TRANSACCIONES or not TRANSACCIONES[token]["decision"]:
        raise HTTPException(status_code=422, detail={"error_message": "Transaction not found"})
    return _estado(token)
