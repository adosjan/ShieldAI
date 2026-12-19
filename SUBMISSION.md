# ShieldAI submission kit

## Project description

**ShieldAI — Document risk review with shielded Zcash checkout**

Freelancers and small teams often have to review vendor agreements without a dedicated legal or procurement team. ShieldAI turns a PDF or text agreement into a summary, a list of material risks with excerpts, and concrete next steps. The free local preview screens for common contract clauses. For a full AI report, the checkout creates a one-time shielded Zcash testnet address and verifies the confirmed amount through its wallet before triggering a metered Overpay Inference order. Users explicitly consent before extracted text leaves the ShieldAI server. Files are processed in memory, and payment records are kept separately from document contents.

The commercial design is one payment per report. The hackathon demo uses TAZ, and the operator-funded inference cost is available from the Overpay receipt when supplied.

## Telegram caption

**ShieldAI · Zcash Build Weekend**

Review an agreement before you sign. ShieldAI turns a PDF or TXT into a summary, risk findings with excerpts, and actions to take next. The local preview is free. The AI workflow uses shielded Zcash testnet checkout and Overpay Inference, with explicit consent before any extracted text is shared.

Demo video attached · GitHub [insert approved repository URL] · Category: Payments, Finance & Commerce · Challenge: Overpay Open for Business

## Demo script · 2 minutes 45 seconds

| Time | On screen and narration |
| --- | --- |
| 0:00–0:20 | Open the workspace. “If you’re a freelancer or a small team, a vendor agreement can hide costly renewal and liability clauses. ShieldAI gives you a first pass before you sign.” |
| 0:20–0:50 | Load the fictional vendor agreement. Run **Local preview**. “This review runs on the ShieldAI server. It flags the 60-day cancellation notice and points to the relevant wording.” |
| 0:50–1:30 | Create the checkout in a clean testnet session. Show the ZIP 321 QR and switch to the testnet wallet to make the transfer. “Each invoice has its own shielded Orchard address. This is testnet TAZ.” Cut the wait for a block. Return to the same invoice and show the actual confirmed amount and transaction ID. |
| 1:30–2:20 | With prior approval, select the consent box and submit one approved Overpay order using the fictional document. Cut the wait for fulfillment. Show the actual report label, evidence and recommendation. If supplied, point to the reported inference cost. “The wallet verifies payment first. Only then can the user consent to share the extracted text for Overpay inference.” |
| 2:20–2:45 | Open the data handling panel. “ShieldAI processes the file in memory. The document stays off-chain. Overpay and its upstream provider receive the extracted text for live analysis. The business model is one payment per review.” |

Record only steps verified on screen. If either live integration is pending, label that limitation and show the verified flow. Keep seed phrases, tokens, account data and personal details out of the frame. You can cut waiting time and return to the same session and transaction.

## Submission checklist

- Confirm public team names and roles for the README. Keep phone and email in the submission form.
- After owner approval, publish the repository so judges can access it. Use the exact full commit hash of the reviewed default-branch version.
- Post the video, up to three minutes, to the [Telegram submission topic linked in the form](https://buildz.cash/submit). Copy the post link.
- Submit by **December 20, 2026, 23:59 UTC+5**. Team submissions use the Luma email, Kazakhstan phone number, organization, demo link, accessible GitHub URL, and full commit hash. The general rules say to use the same video, repo, and commit in a category entry and a second challenge entry when entering both. Check the form labels in the live UI before submitting. [Organizer rules](https://buildz.cash/#rules).
