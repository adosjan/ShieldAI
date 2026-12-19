# ShieldAI

## 19 December 2026

- Initial workspace contained only this status file and an empty Git repository.
- Reviewed the event rules, submission form and Overpay Kickstart. The event permits testnet. The published deadline is 20 December at 23:59 UTC+5.
- The unauthenticated Overpay catalog returned the AI Inference listing. No orders, charges or transactions have been created.
- Verified Overpay’s own challenge rules and inference example. A working test payment qualifies, and the published example reads the model output from `delivered_content.description`.
- Implemented the Python workspace, PDF/TXT extraction, local report, consent flow, shielded testnet checkout and Overpay order integration. Added an English README, submission kit, environment template and GitHub Actions workflow.
- Installed the pinned direct dependencies. Nine offline tests passed. Chromium at 1440×950 and 390×844 loaded the sample and rendered the report with no page errors, external requests or horizontal overflow.
- zecd 0.9.0 correctly rejected the live NU8 chain. The official zecd 0.11.0-rc1 binary passed a SHA-256 release check and connected to `testnet.zec.rocks:443` over TLS at testnet height 4,761,766. The local app issued an Orchard-only invoice and initially reported zero receipts.
- Fauzec reported a free 1 TAZ claim as confirmed. The receiving wallet showed zero, and independent public Zebra RPC reported that transaction absent from its best chain and mempool. ShieldAI left the invoice unpaid.
- **Live Zcash checkout verified.** Valar Group broadcast `a972f3175acb24bc9627dd0b0959619e361ea24230e4a7974b52c56175d9321c` to the public testnet. ShieldAI’s receiving wallet reported 0.125 TAZ against the 0.01 TAZ invoice and returned `paid: true` with seven confirmations. Chromium displayed the confirmed receipt, transaction ID, QR and wallet link. The test used free TAZ. No personal funds were spent.
- The owner authorized one live Overpay test using existing credits, capped at $0.25. The paid test requires a local developer key. No Overpay order or charge has been initiated.
