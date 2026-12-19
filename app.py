import os
import secrets
import sqlite3
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

import qrcode
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request, send_file, session, url_for
from waitress import serve

from shieldai.analysis import preview
from shieldai.documents import MAX_BYTES, DocumentError, extract_text
from shieldai.integrations import DEFAULT_MODEL, FINAL_FAILURES, MAX_AUTH_CENTS, Overpay, ServiceError, ZcashWallet, inference_result
from shieldai.store import Store


ROOT = Path(__file__).resolve().parent
SAMPLE = ROOT / "examples" / "vendor-agreement.txt"
ZAT = Decimal("0.00000001")


def create_app(config=None, wallet=None, provider=None):
    load_dotenv(ROOT / ".env")
    app = Flask(__name__)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SHIELDAI_SECRET_KEY") or secrets.token_hex(32),
        TESTNET_ENABLED=os.environ.get("SHIELDAI_TESTNET") == "1",
        OVERPAY_ENABLED=os.environ.get("OVERPAY_ENABLED") == "1",
        OVERPAY_MAX_ORDERS=int(os.environ.get("OVERPAY_MAX_ORDERS", "1")),
        SESSION_COOKIE_SECURE=os.environ.get("SHIELDAI_SECURE_COOKIE") == "1",
        SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
        MAX_CONTENT_LENGTH=MAX_BYTES,
        DB_PATH=os.environ.get("SHIELDAI_DB_PATH") or ROOT / "instance" / "shieldai.sqlite3",
        AMOUNT_ZAT=int(os.environ.get("ZCASH_PRICE_ZAT", "1000000")),
    )
    if config:
        app.config.update(config)
    if not 0 < app.config["AMOUNT_ZAT"] <= 100_000_000 or app.config["OVERPAY_MAX_ORDERS"] < 1:
        raise ValueError("Use a 1–100000000 zatoshi test price and at least one order slot.")
    if app.config["TESTNET_ENABLED"] and wallet is None:
        rpc_url = os.environ.get("ZCASH_RPC_URL", "http://127.0.0.1:18232/")
        rpc = urlsplit(rpc_url)
        user, password = os.environ.get("ZCASH_RPC_USER"), os.environ.get("ZCASH_RPC_PASSWORD")
        cookie = os.environ.get("ZCASH_RPC_COOKIE")
        depth = int(os.environ.get("ZCASH_CONFIRMATIONS", "1"))
        if (not 1 <= depth <= 30 or not (cookie or (user and password)) or rpc.username or rpc.password
                or (rpc.scheme != "https" and (rpc.scheme != "http" or rpc.hostname not in {"127.0.0.1", "::1", "localhost"}))):
            raise ValueError("Use authenticated loopback HTTP or private HTTPS RPC and 1–30 confirmations.")
        wallet = ZcashWallet(rpc_url, user, password, depth, Path(cookie) if cookie else None)
    if app.config["OVERPAY_ENABLED"] and provider is None:
        provider = Overpay(os.environ.get("OVERPAY_TOKEN"), os.environ.get("OVERPAY_MODEL", DEFAULT_MODEL),
                           int(os.environ.get("OVERPAY_AUTH_CENTS", str(MAX_AUTH_CENTS))),
                           os.environ.get("OVERPAY_CA_BUNDLE") or True)
    if app.config["OVERPAY_ENABLED"] and not app.config["TESTNET_ENABLED"]:
        raise ValueError("Enable Zcash testnet checkout before enabling paid analysis.")
    store = Store(app.config["DB_PATH"])

    def error(message, status):
        return jsonify(error=message), status

    def browser():
        if "browser" not in session:
            session["browser"] = secrets.token_urlsafe(32)
        return session["browser"]

    def invoice(reference):
        return store.invoice(reference, session.get("browser"))

    def money(amount):
        return format(amount.quantize(ZAT), "f").rstrip("0").rstrip(".") or "0"

    def uri(row):
        return f"zcash:{row['address']}?amount={money(row['amount_zat'] * ZAT)}"

    def invoice_view(row):
        return dict(id=row["id"], address=row["address"], amount=money(row["amount_zat"] * ZAT),
                    uri=uri(row), qr=url_for("payment_qr", reference=row["id"]),
                    confirmations_required=wallet.confirmations, state=row["state"])

    @app.before_request
    def verify_request():
        if request.method == "POST" and not secrets.compare_digest(
                request.headers.get("X-Workspace-Token", "").encode(), session.get("browser", "-").encode()):
            return error("Refresh the workspace and try again.", 403)

    @app.after_request
    def response_headers(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; object-src 'none'; form-action 'none'"
        )
        return response

    @app.errorhandler(413)
    def too_large(_):
        return error("Choose a file of up to 4 MB.", 413)

    @app.errorhandler(DocumentError)
    def invalid_document(failure):
        return error(str(failure), 422)

    @app.errorhandler(ServiceError)
    def unavailable(failure):
        return error(str(failure), 503)

    @app.get("/")
    def index():
        return render_template("index.html", csrf=browser(), live=app.config["OVERPAY_ENABLED"],
                               testnet=app.config["TESTNET_ENABLED"],
                               price=money(app.config["AMOUNT_ZAT"] * ZAT))

    @app.get("/sample.txt")
    def sample():
        return send_file(SAMPLE, mimetype="text/plain")

    def document():
        return extract_text(request.get_data(cache=False), request.headers.get("X-Document-Type"))

    @app.post("/api/preview")
    def local_preview():
        return jsonify(report=preview(document()), source="Local preview")

    @app.get("/api/invoices/current")
    def current_invoice():
        row = invoice(session.get("invoice"))
        return jsonify(invoice=invoice_view(row) if row and app.config["TESTNET_ENABLED"] else None)

    @app.post("/api/invoices")
    def create_invoice():
        if not app.config["TESTNET_ENABLED"]:
            return error("Testnet checkout is disabled. Use the local preview.", 503)
        row = invoice(session.get("invoice"))
        if row and (row["state"] in {"ready", "submitting"} or request.args.get("new") != "1"):
            return jsonify(invoice=invoice_view(row))
        if app.config["OVERPAY_ENABLED"] and not store.has_budget(app.config["OVERPAY_MAX_ORDERS"]):
            return error("This deployment has reached its Overpay order limit.", 503)
        reference = str(uuid4())
        address = wallet.new_address()
        try:
            store.add(reference, browser(), address, app.config["AMOUNT_ZAT"])
        except sqlite3.IntegrityError:
            raise ServiceError("The wallet did not issue a fresh address.") from None
        session["invoice"] = reference
        return jsonify(invoice=invoice_view(invoice(reference))), 201

    @app.get("/api/invoices/<reference>/qr.png")
    def payment_qr(reference):
        row = invoice(reference)
        if row is None or not app.config["TESTNET_ENABLED"]:
            return error("Invoice not found.", 404)
        image = BytesIO()
        qrcode.make(uri(row)).save(image, format="PNG")
        image.seek(0)
        return send_file(image, mimetype="image/png")

    def receipt(row):
        amount, txids, depth = wallet.receipt(row["address"])
        return dict(paid=amount >= row["amount_zat"] * ZAT,
                    received=money(amount), txids=txids, confirmations=depth)

    @app.get("/api/invoices/<reference>/payment")
    def payment(reference):
        row = invoice(reference)
        if row is None or not app.config["TESTNET_ENABLED"]:
            return error("Invoice not found.", 404)
        return jsonify(receipt(row))

    @app.post("/api/invoices/<reference>/analysis")
    def analyze(reference):
        row = invoice(reference)
        if row is None:
            return error("Invoice not found.", 404)
        if not app.config["OVERPAY_ENABLED"]:
            return error("Overpay analysis is disabled.", 503)
        if row["state"] != "ready":
            return error("This invoice already has an analysis attempt. Check its status.", 409)
        if request.headers.get("X-Overpay-Consent") != "yes":
            return error("Consent is required before sending text to Overpay.", 400)
        if not receipt(row)["paid"]:
            return error("The full testnet amount must be confirmed first.", 402)
        content = document()
        claimed = store.claim(reference, browser(), app.config["OVERPAY_MAX_ORDERS"])
        if claimed == "budget":
            return error("This deployment has reached its Overpay order limit.", 503)
        if claimed != "claimed":
            return error("This invoice already has an analysis attempt. Check its status.", 409)
        try:
            order = provider.place(reference, content)
        except ServiceError as failure:
            if failure.status in {400, 401, 402, 403, 404, 422}:
                store.order(reference, None, "failed")
                return error("Overpay declined the order. Contact the operator before paying again.", 502)
            return jsonify(state="submitting"), 202
        store.order(reference, order["id"])
        return jsonify(state="ordered"), 202

    @app.get("/api/invoices/<reference>/analysis")
    def analysis_status(reference):
        row = invoice(reference)
        if row is None:
            return error("Invoice not found.", 404)
        if not app.config["OVERPAY_ENABLED"]:
            return error("Overpay analysis is disabled.", 503)
        if row["state"] == "failed":
            return error("This order could not be completed. Contact the operator for help.", 502)
        if row["state"] == "ready":
            return jsonify(state="ready")
        order_id = row["order_id"]
        if not order_id:
            recovered = provider.recover(reference)
            if recovered is None:
                return jsonify(state="submitting"), 202
            order_id = recovered["id"]
            store.order(reference, order_id)
        order = provider.order(order_id)
        state = order.get("fulfillment_status")
        if state in FINAL_FAILURES or order.get("payment_status") in {"pending", "expired", "cancelled"}:
            store.order(reference, order_id, "failed")
            return error("Overpay did not complete this order. Contact the operator for help.", 502)
        if state != "delivered":
            return jsonify(state="ordered"), 202
        try:
            result = inference_result(order)
        except (ValueError, TypeError, KeyError):
            store.order(reference, order_id, "failed")
            return error("Overpay delivered an unreadable report. Contact the operator for help.", 502)
        store.order(reference, order_id, "delivered")
        return jsonify(state="delivered", source="Overpay AI", order_id=order_id, **result)

    return app


if __name__ == "__main__":
    application = create_app()
    print("ShieldAI is available at http://127.0.0.1:8000", flush=True)
    serve(application, host="127.0.0.1", port=8000, max_request_body_size=MAX_BYTES,
          inbuf_overflow=MAX_BYTES + 1)
