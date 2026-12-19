# ShieldAI

- **Category** — Payments, Finance & Commerce
- **Challenge** — Overpay Open for Business
- **Event** — Zcash Build Weekend, 19–20 December 2026

## 1. Team

- Project repository owner and contact — [@adosjan](https://github.com/adosjan). The event submission should use the participating team members’ registered names.
- Codex provided substantial AI-assisted implementation, documentation and test development. The initial workspace contained an empty Git repository and a status file. The application uses Flask, pypdf, qrcode, the Overpay buyer API and the zecd wallet RPC. The sample agreement is fictional.

## 2. Project Description

ShieldAI helps freelancers and small teams review a contract before signing. It takes a text-based PDF or TXT and returns a concise summary, risk findings with supporting excerpts, and recommended actions. The local preview uses simple rules and works without any account. The paid flow submits a single metered inference order to Overpay after confirming payment and receiving separate consent to share extracted text.

The business model is one payment per report. The demo sells the report for 0.01 TAZ by default. TAZ has no monetary value. Overpay inference is paid from the operator’s prepaid credits, and any returned inference cost is displayed with the report. The MVP measures inference cost per report. Treasury refills, real revenue and break-even are outside the demo.

## 3. Zcash Integration

1. ShieldAI requests a new Orchard-only Unified Address for each invoice from a dedicated zecd testnet wallet.
2. The payment link and QR use ZIP 321. Customers pay from their own testnet wallet.
3. ShieldAI queries `listreceivedbyaddress` for that exact address and minimum confirmation depth. The wallet returns the confirmed amount and transaction IDs. Partial receipts can add up to the invoice total. The server rechecks payment before placing an Overpay order.
4. Each invoice can start one order. SQLite reserves an authorization slot atomically. The request uses the invoice UUID as its Overpay idempotency key and client session label. If the connection drops after submission, the app looks up the order by session label without placing a second order.

The payment uses shielded Orchard receivers, so the chain does not publicly expose the payment recipient or amount for that shielded output. The recipient wallet and ShieldAI see the amount, invoice address and transaction IDs. The operator’s chain infrastructure supplies the wallet’s view of confirmations. The chain never gets document data. ShieldAI’s application server holds the file and extracted text in memory while processing, with no upload or report storage. SQLite records invoice amount, recipient address, an opaque browser identifier and Overpay order metadata. The browser uses a signed session cookie. For live analysis, Overpay and its upstream provider receive the extracted text and may retain request and delivery data under their policies. Only upload documents you’re authorized to share. Use a synthetic or redacted excerpt for the demo.

Overpay confirms that a working test payment qualifies for its challenge. A real sale or proof that revenue covers inference can strengthen the entry. [Overpay challenge rules](https://overpay.com/zcash-build).

References — [ZIP 321](https://zips.z.cash/zip-0321), [zecd wallet RPC](https://zecd.org/rpc/wallet-balances.html), [Overpay Kickstart](https://overpay.com/docs/kickstart), [Overpay orders](https://overpay.com/docs/reference/orders), [published inference listing](https://overpay.com/api/v1/listings/7d695e95-6c9c-5a26-a685-57fec7f8bfad).

## 4. Installation

Use Python 3.10+ (3.12 recommended) and a browser. For preview and offline tests, no wallet or Overpay credentials are required.

PowerShell

```powershell
python -m venv .venv
& .venv/Scripts/python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
& .venv/Scripts/python.exe app.py
```

macOS or Linux

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env
.venv/bin/python app.py
```

## 5. Running the Project

Open [the local workspace](http://127.0.0.1:8000), choose **Load sample**, then **Run local preview**. Try `examples/vendor-agreement.txt` or your own PDF with a text layer. The local preview does not contact external services.

### Zcash testnet checkout

1. Provision a dedicated, synchronized zecd testnet wallet. Use a wallet build that understands NU8, such as [zecd 0.11.0-rc1](https://github.com/zecrocks/zecd/releases/tag/v0.11.0-rc1), and follow the [zecd quickstart](https://zecd.org/quickstart.html). To check the public lightwalletd route with that release, run `zecd --testnet --server https://testnet.zec.rocks:443 chain-info`. Set the same URL in `[backend] server` for initialization and operation. For a full-node backend, use a synchronized NU8-compatible Zebra. Keep wallet RPC on loopback or a private HTTPS connection. Use testnet exclusively.
2. Set a stable random `SHIELDAI_SECRET_KEY` in `.env` (`python -c "import secrets; print(secrets.token_hex(32))"`). Set `SHIELDAI_TESTNET=1` and configure `ZCASH_RPC_URL` plus `ZCASH_RPC_COOKIE` or the RPC user and password. Restart ShieldAI. The default confirmation depth is one block and is configurable.
3. Open the local workspace, load the fictional sample, and create the testnet invoice. Fund your testnet wallet through the event-listed [Valar Group faucet](https://faucet.testnet.valargroup.dev/) or [Fauzec](https://fauzec.com/), then send the displayed TAZ amount by QR or wallet link. Use **Check payment** after the next block. The transaction IDs appear when the receiving wallet recognizes a confirmed receipt. You can also send the faucet drip directly to a one-time invoice address for a receive-only test, which will exceed the default invoice amount.

With `OVERPAY_ENABLED=0`, checkout is explicitly labeled **Payment verification only**. Verify the Zcash flow without spending Overpay credits.

### Overpay inference

1. Obtain permission to spend credits before enabling live inference. Create a dedicated [Overpay developer key](https://overpay.com/docs/kickstart) with a total limit of $0.25 for the first test. Store it only in `.env` or the server’s secrets store. Keep `OVERPAY_MAX_ORDERS=1` and `OVERPAY_AUTH_CENTS=25` for the first test. The local order limit counts attempts, including uncertain ones.
2. Add `OVERPAY_TOKEN`, set `OVERPAY_ENABLED=1`, and restart the app with the same database and secret. Choose the fictional sample, confirm a testnet invoice, agree to the external data transfer, then click **Run Overpay AI analysis** once. No automatic retries can submit another paid order. If the browser times out, reload the same workspace to resume lookup.
3. Compare the delivered report and usage against your Overpay order ledger. A provider order can be refused or fail. Investigate before authorizing another attempt. Do not erase the SQLite database to reset the attempt guard. No application workflow tops up credits or spends the merchant’s Zcash.

## 6. Testing

```bash
python -m unittest discover -s tests -v
```

Offline tests cover PDF and TXT extraction, malformed inputs, local analysis, wallet network and exact-address checks, confirmation and amount checks, consent, invoice isolation, the documented Overpay request, order recovery, and authorization race handling. Wallet/provider fixtures exercise the wiring without broadcasting a transaction or placing a paid Overpay order. See [STATUS.md](STATUS.md) for the latest live verification evidence.

Expected manual behavior — the local preview flags the fictional sample’s automatic renewal, unilateral price changes, non-refundable fees, unlimited liability and open-ended data retention. With real integrations enabled, a confirmed testnet receipt unlocks the live analysis button after consent. The resulting report is labeled **Overpay AI**. The application never substitutes the local preview for a failed provider result.

## 7. Project Limitations

- PDF support requires readable text. OCR, password-protected PDFs and documents above 40 pages, 4 MB or 24,000 extracted characters are outside this MVP. Use short, text-based documents for the demo.
- Reports assist human review. Validate AI quotes, findings and suggested actions against the source document.
- The demo is testnet-only, for local use or a controlled pilot. It uses a browser session instead of user accounts. Keep the same secret and database to resume invoices. The operator must reconcile abandoned, failed or overpaid invoices manually. Adding a new session may issue another testnet address. The app reserves its spend budget when analysis starts.
- A public service would need HTTPS, ingress rate limits, PDF workload isolation and operating policies for sensitive content and failed invoices. Configure any reverse proxy to avoid disk buffering of uploaded request bodies. Use a separate testnet wallet and never expose wallet RPC credentials to the browser.

Submission copy and the video script are in [SUBMISSION.md](SUBMISSION.md). The organizer’s [rules and deadline](https://buildz.cash/), [challenge page](https://buildz.cash/challenge/overpay) and [submission form](https://buildz.cash/submit) are the source of truth.
