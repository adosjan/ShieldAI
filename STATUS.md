# ShieldAI

## 19 December 2026

- Initial workspace contained only this status file and an empty Git repository.
- Reviewed the event rules, submission form and Overpay Kickstart. The event permits testnet. The published deadline is 20 December at 23:59 UTC+5.
- The unauthenticated Overpay catalog returned the AI Inference listing without creating an order or a charge.
- Verified Overpay’s own challenge rules and inference example. A working test payment qualifies, and the published example reads the model output from `delivered_content.description`.
- Implemented the Python workspace, PDF/TXT extraction, local report, consent flow, shielded testnet checkout and Overpay order integration. Added an English README, submission kit, environment template and GitHub Actions workflow.
- Installed the pinned direct dependencies. Nine offline tests passed. Chromium at 1440×950 and 390×844 loaded the sample and rendered the report with no page errors, external requests or horizontal overflow.
- zecd 0.9.0 correctly rejected the live NU8 chain. The official zecd 0.11.0-rc1 binary passed a SHA-256 release check and connected to `testnet.zec.rocks:443` over TLS at testnet height 4,761,766. The local app issued an Orchard-only invoice and initially reported zero receipts.
- Fauzec reported a free 1 TAZ claim as confirmed. The receiving wallet showed zero, and independent public Zebra RPC reported that transaction absent from its best chain and mempool. ShieldAI left the invoice unpaid.
- **Live Zcash checkout verified.** Valar Group broadcast `a972f3175acb24bc9627dd0b0959619e361ea24230e4a7974b52c56175d9321c` to the public testnet. ShieldAI’s receiving wallet reported 0.125 TAZ against the 0.01 TAZ invoice and returned `paid: true` with seven confirmations. Chromium displayed the confirmed receipt, transaction ID, QR and wallet link. The test used free TAZ. No personal funds were spent.
- **Live Overpay inference verified.** One approved order ran on `openai/gpt-5-mini` using the fictional `examples/vendor-agreement.txt`, after the backend rechecked the confirmed Zcash testnet receipt and received external-processing consent. Overpay returned `paid` and `delivered`. Its credit ledger showed a $0.25 hold, a $0.24571 release and a net charge of **$0.00429** from existing credits. Read-only lookup by invoice reference returned exactly one order. No new transfer, credit top-up, or personal spending was required.
- The delivered report contained a summary, five findings and five recommendations. All five evidence excerpts matched the sample after whitespace normalization. Findings covered liability, fee changes, non-refundable fees, renewal and data retention.
- Chromium displayed the genuine testnet receipt, delivered report and inference cost at 1440×950 and 390×844. The invoice now refreshes payment status on reload. With a simulated wallet-sync response, the interface explained the delay and still displayed the already delivered report. Nine offline tests also passed after the live test.
