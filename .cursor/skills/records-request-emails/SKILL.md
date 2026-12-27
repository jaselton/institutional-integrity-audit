---
name: records-request-emails
description: Use this when the owner wants to turn an open research or grant audit gap into a narrow records-request email draft.
license: MIT
---

# Records-request emails

Use this to turn an open gap from a research or grant audit into a narrow records-request email draft. It maps the gap to records and drafts the email. For the full request workflow, tracking and appeals, hand off to the matching records skill listed below.

## Rules
- Drafts only. The owner approves the exact text, the recipient and any fees before anything is sent or submitted. Never send, file or pay on the owner's behalf.
- Neutral tone. Ask for existing records. Don't include allegations, conclusions from the audit, or claims of intent. Name people and institutions only to identify the records.
- Don't request patient records, student records, personnel files, or other personal records. Say that personal identifiers may be redacted.
- Check first whether the record is already public, for example in an agency reading room, an open-data portal, a published report, or an earlier release.
- Verify every award number, DOI, name and date against the primary source on the day you draft, and copy it exactly.
- Not legal advice.

## 1. Start from one gap
Write down the question the audit couldn't answer from public sources, and the narrowest existing record that would answer it. One gap per request where possible. Broad requests cause delays and fees.

## 2. Map the gap to records
| Open gap | Records that could answer it |
|---|---|
| What the award was approved to do, and how it changed | Federal grant award file: application, notice of award, modifications, and award correspondence |
| Whether reported progress matches the award's aims | Annual or final progress reports (for example NIH progress reports) |
| How award funds were budgeted and spent | Approved budgets, budget revisions, and federal financial reports or expenditure reports |
| Who was paid, when and how much | Payment registers, drawdown records, and ledgers for the award |
| What a payment was for | Invoices and supporting receipts for the award, within a stated date range |
| What a subrecipient was engaged to do | Subaward agreements, amendments, and subrecipient reports |
| Whether outside interests were disclosed | Conflict-of-interest disclosures and management plans for the named award or investigators, where releasable |
| Whether an institution reviewed a published concern | Completed research-integrity inquiry or investigation reports, where releasable, and any related agency findings |

Ask for completed reports only. Ongoing inquiries are usually withheld, and reports may be released with names redacted.

## 3. Choose the holder and route
- **Federal agency records**, such as the funding agency's award file, progress reports, financial reports, or an agency inspector general's completed reports: use the integrity-federal-foia skill (`skills/integrity-federal-foia/SKILL.md`).
- **State university and other state or local body records**, such as a public university's award files, payment registers, invoices, subaward agreements or disclosures: use the integrity-state-pir skill (`skills/integrity-state-pir/SKILL.md`). Find the records office on the institution's own public-records page.
- **Informal copy requests** to clerks, archives, libraries or records offices that provide copies on request: use the integrity-records-request skill (`skills/integrity-records-request/SKILL.md`).
- **Private universities** generally are not subject to public-records laws, so a request to them may be declined. The federal funder may still hold award files, progress reports and financial reports for its grants, so consider a FOIA request to the funding agency instead.
- Some state laws exempt parts of university research records, such as unpublished research. Expect redactions and say so to the owner.
- Use the integrity-foia-memo skill (`skills/integrity-foia-memo/SKILL.md`) for the general drafting checklist and evidence-memo format.

## 4. Draft
- Mark the draft "DRAFT - NOT SENT".
- Give the award number or DOI, the institution, and a firm date range.
- List two to four numbered record categories, phrased as records rather than questions.
- Ask for electronic delivery, and for native spreadsheet or CSV for data where available.
- Ask for a fee estimate before any charges above an amount the owner chooses. Don't insert a default amount or a fee waiver unless the owner asks.
- Allow standard redactions of personal identifiers and ask for all segregable portions.
- Present the draft with the proposed recipient, channel, source URL and date checked, and any placeholders the owner must fill in.

## 5. Templates

Grant award and expenditure records:

```
DRAFT - NOT SENT
To: [records office or FOIA office], verified [URL] on [date]

Subject: Records request: award [award number], [institution]

[Opening line required by the applicable law, if any.] I request copies of the following records concerning award [award number] to [institution], for [start date] through [end date]:

1. The notice of award and any modifications or amendments;
2. Annual and final progress reports;
3. Approved budgets, budget revisions, and federal financial or expenditure reports.

You may redact personal identifiers. Please send records electronically, with spreadsheets in native format where available. Please send an estimate before any fees exceed $[amount chosen by owner].

[Requester name]
[Requester email]
```

Payment records:

```
DRAFT - NOT SENT
To: [records office], verified [URL] on [date]

Subject: Records request: payments under award [award number]

I request copies of the following records for award [award number] to [institution], for [start date] through [end date]:

1. The payment register, ledger or drawdown record for the award;
2. Invoices and supporting receipts paid under the award;
3. Subaward agreements and amendments issued under the award.

You may redact personal identifiers, bank account numbers and tax identification numbers. Please send records electronically, with spreadsheets in native format where available. Please send an estimate before any fees exceed $[amount chosen by owner].

[Requester name]
[Requester email]
```

Follow-up on a pending request:

```
DRAFT - NOT SENT
To: [records office], same thread as the original request

Subject: Follow-up: records request [reference number], award [award number]

Hello,

I am following up on my request of [date], reference [reference number], for records concerning award [award number]. Could you please let me know its status and whether you need anything from me to continue?

If some records are ready, I would be grateful to receive those first. Thank you for your help.

[Requester name]
[Requester email]
```

## 6. After approval
Once the owner approves and sends a request, track it with the log and follow-up steps in the matching records skill. When records arrive, compare them with each numbered item, and treat them as records for further review, not proof of wrongdoing.
