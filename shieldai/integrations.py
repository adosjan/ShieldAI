import json
import re
from decimal import Decimal
from urllib.parse import quote

import requests

from .analysis import INSTRUCTIONS, parse_report


OVERPAY_API = "https://overpay.com/api/v1"
LISTING_ID = "7d695e95-6c9c-5a26-a685-57fec7f8bfad"
DEFAULT_MODEL = "openai/gpt-5-mini"
MAX_AUTH_CENTS = 25
FINAL_FAILURES = {"failed", "cancelled", "rejected"}
TEST_ADDRESS = re.compile(r"utest1[0-9a-z]+\Z")
TXID = re.compile(r"[0-9a-f]{64}\Z")


class ServiceError(RuntimeError):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


class Overpay:
    def __init__(self, token, model=DEFAULT_MODEL, cents=MAX_AUTH_CENTS, verify=True):
        if not token or not 1 <= cents <= MAX_AUTH_CENTS:
            raise ValueError("Configure an Overpay token and a 1–25 cent authorization.")
        self.token, self.model, self.cents, self.verify = token, model, cents, verify

    def request(self, method, path, **options):
        headers = options.pop("headers", {})
        headers.update(Authorization=f"Bearer {self.token}", Accept="application/json")
        try:
            response = requests.request(method, OVERPAY_API + path, headers=headers,
                                        timeout=(5, 15), allow_redirects=False, verify=self.verify, **options)
            if not 200 <= response.status_code < 300:
                raise ServiceError("Overpay could not process the request.", response.status_code)
            payload = response.json(parse_float=Decimal)
            if not isinstance(payload, dict):
                raise ValueError("Invalid response envelope")
            return payload
        except (requests.RequestException, ValueError):
            raise ServiceError("Overpay is temporarily unavailable.") from None

    def place(self, reference, document):
        note = dict(model=self.model, max_tokens=2300, messages=[
            {"role": "system", "content": INSTRUCTIONS},
            {"role": "user", "content": document},
        ])
        payload = self.request("POST", "/orders", headers={"Idempotency-Key": reference}, json={
            "listing_id": LISTING_ID, "buyer_note": json.dumps(note, ensure_ascii=False),
            "authorization_cents": self.cents, "pay": "merchant_credits", "client_session_id": reference,
        })
        return self.order_data(payload)

    @staticmethod
    def order_data(payload):
        data = payload.get("data")
        if not isinstance(data, dict) or not isinstance(data.get("id"), str) or not data["id"]:
            raise ServiceError("Overpay did not return an order reference.")
        return data

    def recover(self, reference):
        data = self.request("GET", "/orders", params={"client_session_id": reference}).get("data")
        if not isinstance(data, list):
            raise ServiceError("Overpay did not return an order list.")
        if not data:
            return None
        if len(data) != 1 or not isinstance(data[0], dict):
            raise ServiceError("The order needs operator review.")
        return self.order_data({"data": data[0]})

    def order(self, order_id):
        return self.order_data(self.request("GET", "/orders/" + quote(order_id, safe="")))


def inference_result(order):
    if order.get("payment_status") != "paid":
        raise ValueError("The order was not paid")
    delivery = json.loads(order["delivered_content"], parse_float=Decimal)
    if not isinstance(delivery, dict) or delivery.get("error"):
        raise ValueError("Overpay returned an inference error")
    description = delivery.get("description")
    if not isinstance(description, str):
        raise ValueError("Missing inference output")
    usage = delivery.get("usage")
    cost = usage.get("cost") if isinstance(usage, dict) else None
    return dict(report=parse_report(description),
                model=delivery.get("model") if isinstance(delivery.get("model"), str) else None,
                cost_usd=str(cost) if isinstance(cost, (int, Decimal)) and not isinstance(cost, bool) else None)


class ZcashWallet:
    def __init__(self, url, user, password, confirmations, cookie=None):
        self.url, self.auth = url, (user, password)
        self.confirmations, self.cookie = confirmations, cookie

    def rpc(self, method, *params):
        try:
            auth = tuple(self.cookie.read_text(encoding="utf-8").strip().split(":", 1)) if self.cookie else self.auth
            if len(auth) != 2 or not all(auth):
                raise ValueError("Missing RPC credentials")
            response = requests.post(self.url, auth=auth, timeout=(3, 8), allow_redirects=False,
                                     json={"jsonrpc": "1.0", "id": "shieldai", "method": method, "params": params})
            response.raise_for_status()
            payload = response.json(parse_float=Decimal)
            if not isinstance(payload, dict) or payload.get("error") is not None or "result" not in payload:
                raise ValueError("RPC error")
            return payload["result"]
        except (requests.RequestException, OSError, ValueError):
            raise ServiceError("Zcash wallet is unavailable. Try again after it reconnects.") from None

    def check_chain(self):
        chain = self.rpc("getblockchaininfo")
        if not isinstance(chain, dict) or chain.get("chain") != "test":
            raise ServiceError("Checkout requires a Zcash testnet wallet.")
        blocks, headers = chain.get("blocks"), chain.get("headers")
        if (chain.get("initialblockdownload") is not False or type(blocks) is not int
                or type(headers) is not int or blocks <= 0 or headers - blocks > 1):
            raise ServiceError("The Zcash testnet wallet is still syncing.")

    def new_address(self):
        self.check_chain()
        result = self.rpc("z_getaddressforaccount", 0, ["orchard"])
        address = result.get("address") if isinstance(result, dict) else None
        if (not isinstance(address, str) or not TEST_ADDRESS.fullmatch(address)
                or result.get("receiver_types") != ["orchard"]):
            raise ServiceError("The wallet did not return an Orchard testnet address.")
        return address

    def receipt(self, address):
        self.check_chain()
        rows = self.rpc("listreceivedbyaddress", self.confirmations, False, False, address)
        if isinstance(rows, list):
            if not rows:
                return Decimal(0), [], 0
            if len(rows) == 1 and isinstance(rows[0], dict) and rows[0].get("address") == address:
                row = rows[0]
                amount, txids, depth = row.get("amount"), row.get("txids"), row.get("confirmations")
                if (type(amount) in (Decimal, int) and amount > 0 and type(depth) is int
                        and depth >= self.confirmations and isinstance(txids, list) and txids
                        and all(isinstance(txid, str) and TXID.fullmatch(txid) for txid in txids)):
                    return Decimal(amount), txids, depth
        raise ServiceError("The Zcash wallet returned an invalid receipt.")
