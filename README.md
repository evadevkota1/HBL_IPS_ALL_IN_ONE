# HBL NCHL-IPS Auto-Filler — Insurance + Custom Office

This local Flask app supports both HBL insurance forms and Nepal Customs Declaration / Custom Office payments.

## Custom Office behavior
- Extracts the customs office name from the uploaded declaration and puts it in **Creditor Name**.
- For the supplied declaration, the extracted creditor is **BHAIRAHAWA CUSTOMS OFFICE**.
- Extracts the customs reference code and puts it in **Beneficiary's Code**. For the supplied declaration this is **M 90819**.
- The Beneficiary's Code is displayed as the complete value in the code field (not only the first character).
- Keeps beneficiary bank, branch, and account blank.
- Uses **Total declaration** for the payment amount.
- Uses the declaration date in the transaction reference.
- Uses today's computer date for the HBL form date.
- Uses Patan as the sending branch/address.
- Selects **Others** and writes **CUSTOM OFFICE**; Insurance is not selected.

## Self Transfer (account to account)
- New card on the home page: pick any **From** and **To** account from `bank_ac_numbers.xlsx`
  (company accounts, insurance accounts, Trimurti and all other names), enter the amount.
- Amount in words is generated automatically; date is today's date; sending branch is Patan.
- Purpose is **Others** with the text **SELF TRANSFER**; beneficiary bank, branch and account are filled
  from the chosen To account. Both accounts can still be changed on the review page.

## Full customs office name
- Creditor Name now shows the complete office name exactly as written on the declaration,
  including qualifiers, e.g. `BIRGUNJ CUSTOMS OFFICE ICP`, `BIRGUNJ CUSTOMS OFFICE ICD`,
  `BIRGUNJ ICD CUSTOMS OFFICE`, `BHAIRAHAWA CUSTOMS OFFICE`.
- If the declaration has the same office with and without ICP/ICD, the one with ICP/ICD is used.
- Long names that do not fit the boxes continue on the line below the boxes.
