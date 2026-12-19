import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from unittest.mock import Mock, patch

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from app import SAMPLE, create_app
from shieldai.documents import MAX_BYTES, DocumentError, extract_text
from shieldai.integrations import LISTING_ID, Overpay, ServiceError, ZcashWallet
from shieldai.store import Store


TXID = "a" * 64
ADDRESS = "utest1example0"
REPORT = {"summary": "Annual subscription", "risks": [], "recommendations": ["Check the renewal date."]}


def example_pdf():
    writer = PdfWriter()
    page = writer.add_blank_page(300, 200)
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                             NameObject("/Subtype"): NameObject("/Type1"),
                             NameObject("/BaseFont"): NameObject("/Helvetica")})
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({NameObject("/F1"): font}),
    })
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 12 Tf 20 75 Td (Service will automatically renew.) Tj ET")
    page[NameObject("/Contents")] = writer._add_object(stream)
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


class DocumentsTest(unittest.TestCase):
    def test_extract_pdf_and_txt(self):
        self.assertEqual(extract_text(example_pdf(), "pdf"), "Service will automatically renew.")
        self.assertEqual(extract_text("Terms".encode("utf-16"), "txt"), "Terms")

    def test_bad_documents(self):
        for data, kind in [(b"", "txt"), (b"\x00\x01", "txt"), (b"\xff", "txt"),
                           (b"bad", "pdf"), (b"%PDF-malformed", "pdf"), (b"x" * 24001, "txt"),
                           (b"x", "docx")]:
            with self.subTest(kind=kind, size=len(data)), self.assertRaises(DocumentError):
                extract_text(data, kind)


class IntegrationTest(unittest.TestCase):
    @patch("shieldai.integrations.requests.request")
    def test_overpay_order_contract(self, transport):
        transport.return_value.status_code = 201
        transport.return_value.json.return_value = {"data": {"id": "order-1", "payment_status": "paid"}}
        api = Overpay("fixture-token")
        self.assertEqual(api.place("reference", "Private document")['id'], "order-1")
        args, kwargs = transport.call_args
        self.assertEqual(args, ("POST", "https://overpay.com/api/v1/orders"))
        self.assertEqual(kwargs['headers']['Idempotency-Key'], "reference")
        self.assertEqual(kwargs['headers']['Authorization'], "Bearer fixture-token")
        self.assertFalse(kwargs['allow_redirects'])
        body = kwargs['json']
        self.assertEqual(body['authorization_cents'], 25)
        self.assertEqual(body['listing_id'], LISTING_ID)
        self.assertEqual(body['pay'], "merchant_credits")
        self.assertEqual(json.loads(body['buyer_note'])['messages'][1]['content'], "Private document")
        with self.assertRaises(ValueError):
            Overpay("fixture-token", cents=26)

    def test_wallet_chain_and_address_specific_confirmation(self):
        wallet = ZcashWallet("http://localhost:18232", "test", "fixture", 2)
        wallet.rpc = Mock(side_effect=[{"chain": "main"}])
        with self.assertRaises(ServiceError):
            wallet.new_address()
        ready = {"chain": "test", "initialblockdownload": False, "blocks": 20, "headers": 20}
        wallet.rpc = Mock(side_effect=[ready, {"address": ADDRESS, "receiver_types": ["orchard"]}, ready,
                                      [{"address": ADDRESS, "amount": Decimal('.015'), "confirmations": 2, "txids": [TXID]}]])
        self.assertEqual(wallet.new_address(), ADDRESS)
        self.assertEqual(wallet.receipt(ADDRESS), (Decimal('.015'), [TXID], 2))
        wallet.rpc.assert_any_call("z_getaddressforaccount", 0, ["orchard"])
        wallet.rpc.assert_called_with("listreceivedbyaddress", 2, False, False, ADDRESS)
        wallet.rpc = Mock(side_effect=[ready, [{"address": "another", "amount": 1, "confirmations": 2, "txids": [TXID]}]])
        with self.assertRaises(ServiceError):
            wallet.receipt(ADDRESS)


class WorkspaceTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = Path(temp.name) / "test.sqlite3"
        self.wallet = Mock(confirmations=1)
        self.wallet.new_address.return_value = ADDRESS
        self.wallet.receipt.return_value = (Decimal(0), [], 0)
        self.provider = Mock()
        self.provider.place.return_value = {"id": "order-1"}
        self.app = create_app({"TESTING": True, "DB_PATH": self.db, "TESTNET_ENABLED": True,
                               "OVERPAY_ENABLED": True, "OVERPAY_MAX_ORDERS": 1}, self.wallet, self.provider)
        self.client = self.app.test_client()
        self.client.get('/')
        with self.client.session_transaction() as cookie:
            self.headers = {"X-Workspace-Token": cookie['browser']}

    def make_invoice(self):
        response = self.client.post('/api/invoices', headers=self.headers)
        self.assertEqual(response.status_code, 201)
        return response.json['invoice']

    def test_local_preview_csrf_pdf_limit_and_no_external_call(self):
        self.assertEqual(self.client.post('/api/preview').status_code, 403)
        for kind, content in [("txt", SAMPLE.read_bytes()), ("pdf", example_pdf())]:
            headers = self.headers | {"X-Document-Type": kind}
            result = self.client.post('/api/preview', headers=headers, data=content)
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.json['source'], "Local preview")
            self.assertTrue(result.json['report']['risks'])
            self.assertEqual(result.headers['Cache-Control'], "no-store")
        self.assertEqual(self.client.post('/api/preview', headers=headers, data=b'a' * (MAX_BYTES + 1)).status_code, 413)
        self.provider.place.assert_not_called()

    def test_payment_consent_and_one_order_per_invoice(self):
        invoice = self.make_invoice()
        self.assertEqual(invoice['uri'], f'zcash:{ADDRESS}?amount=0.01')
        self.assertEqual(self.client.get(invoice['qr']).mimetype, "image/png")
        path = f"/api/invoices/{invoice['id']}"
        outsider = self.app.test_client()
        self.assertEqual(outsider.get(path + '/payment').status_code, 404)
        self.assertEqual(outsider.get(invoice['qr']).status_code, 404)
        self.wallet.receipt.return_value = (Decimal('.00999999'), [TXID], 5)
        headers = self.headers | {"X-Document-Type": "txt", "X-Overpay-Consent": "yes"}
        self.assertFalse(self.client.get(path + '/payment').json['paid'])
        self.assertEqual(self.client.post(path + '/analysis', data=b'terms', headers=headers).status_code, 402)
        self.wallet.receipt.return_value = (Decimal('.01'), [TXID], 5)
        self.assertTrue(self.client.get(path + '/payment').json['paid'])
        self.assertEqual(self.client.post(path + '/analysis', data=b'terms', headers=self.headers).status_code, 400)
        self.provider.place.assert_not_called()
        self.assertEqual(self.client.post(path + '/analysis', data=b'terms', headers=headers).status_code, 202)
        self.assertEqual(self.client.post(path + '/analysis', data=b'terms', headers=headers).status_code, 409)
        self.provider.place.assert_called_once_with(invoice['id'], 'terms')
        self.provider.order.return_value = {"payment_status": "paid", "fulfillment_status": "delivered",
                                            "delivered_content": json.dumps({"description": json.dumps(REPORT), "usage": {"cost": 0.001}})}
        result = self.client.get(path + '/analysis')
        self.assertEqual(result.json['report'], REPORT)
        self.assertEqual(result.json['cost_usd'], '0.001')
        self.assertNotIn(b'Annual subscription', self.db.read_bytes())
        self.assertNotIn(b'Private document', self.db.read_bytes())

    def test_recovers_uncertain_order_without_second_post(self):
        invoice = self.make_invoice()
        self.wallet.receipt.return_value = (Decimal('.01'), [TXID], 1)
        self.provider.place.side_effect = ServiceError('connection reset')
        path = f"/api/invoices/{invoice['id']}/analysis"
        headers = self.headers | {"X-Document-Type": "txt", "X-Overpay-Consent": "yes"}
        self.assertEqual(self.client.post(path, headers=headers, data=b'terms').json['state'], 'submitting')
        self.provider.recover.return_value = {"id": "order-found"}
        self.provider.order.return_value = {"payment_status": "paid", "fulfillment_status": "processing"}
        self.assertEqual(self.client.get(path).json['state'], 'ordered')
        self.provider.place.assert_called_once()
        self.provider.order.assert_called_once_with('order-found')

    def test_atomic_spend_limit(self):
        store = Store(self.db)
        store.add('first', 'a', 'addr-a', 1)
        store.add('second', 'a', 'addr-b', 1)
        with ThreadPoolExecutor(2) as pool:
            states = list(pool.map(lambda ref: store.claim(ref, 'a', 1), ['first', 'second']))
        self.assertCountEqual(states, ['claimed', 'budget'])

    def test_testnet_checkout_can_be_verified_with_overpay_disabled(self):
        self.app.config['OVERPAY_ENABLED'] = False
        invoice = self.make_invoice()
        self.wallet.receipt.return_value = (Decimal('.01'), [TXID], 1)
        path = f"/api/invoices/{invoice['id']}"
        self.assertTrue(self.client.get(path + '/payment').json['paid'])
        self.assertEqual(self.client.post(path + '/analysis', headers=self.headers).status_code, 503)
        self.provider.place.assert_not_called()


if __name__ == '__main__':
    unittest.main()
