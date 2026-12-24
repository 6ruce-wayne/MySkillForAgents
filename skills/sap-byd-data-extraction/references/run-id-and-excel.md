# Run ID scheme, abbreviations, and checklist conventions

## RUN ID format

`<ModuleAbbr>-<ObjectAbbr>-<YYYYMMDD>-<Revision>`

- `YYYYMMDD` — local date of creating the run (example `20261224`).
- `Revision` — 3 digits starting at `001`; increment only if a rerun is explicitly approved.
- Use hyphen separators and uppercase ASCII. Confirm the exact mapping with the user before creating runs; do not silently truncate if a SAP field rejects the length.

Example: `FIN-ACCT_PAY-20261224-001`

Run Description default: `<Project> - <Extraction Object Name> (<Object Code>)`  
Example: `CHO SAP Migration - Account Determination Groups Payable (ACCT_PAY_LEDGR_AC)`

## Module abbreviations (proposal)

| Module / Category | Abbr |
| --- | --- |
| CRM & Sales | `CRM` |
| Finance & Accounting | `FIN` |
| HR & Payroll | `HR` |
| Manufacturing & Production | `MFG` |
| Purchasing & SRM | `PUR` |
| Service & Projects | `SVC` |
| Supply Chain & Logistics | `SCM` |

## Object abbreviation map (suggested for the 77-object checklist)

Always use the exact `Object Code` from the workbook for matching; abbreviation is only the short token in the Run ID. Some names repeat (`Business Partners`, `Materials`, `Services`), so resolve by code.

### CRM & Sales

| Object Code | Abbr |
| --- | --- |
| ACTIVITY_EMAIL | ACT_EMAIL |
| ACTIVITY_LETTER | ACT_LETTER |
| ACTIVITY_TASK | ACT_TASK |
| ACTIVTIY_APPOINTMENT | ACT_APPT |
| BUSINESS_PARTNER | BUS_PARTNER |
| CAMPAIGN | CAMPAIGN |
| CONTAC_PRIV_ADDRESS | CONT_ADDR |
| CONTACTS | CONTACTS |
| CUSTOMER_CONTRACTS | CUST_CONTR |
| CUSTOMER_HIER | CUST_HIER |
| CUSTOMERS | CUSTOMERS |
| FLEX_DISCOUNT_LIST | DISC_LIST |
| FLEX_FREIGHTS | FREIGHT |
| FLEX_PRICE_LIST | PRICE_LIST |
| FLEX_SURCHARGES | SURCHARGE |
| LEADS | LEADS |
| QUOTE_FOR_CONTRACT | QTE_CONTR |
| RELATIONSHIP_BP | BP_REL |
| SALES_ORDERS | SALES_ORD |
| SALES_QUOTE | SALES_QTE |
| TARGET_GROUP | TGT_GROUP |

Note: `ACTIVTIY_APPOINTMENT` is spelled that way in the checklist; keep the code verbatim for Excel/SAP matching, while the abbreviation can be `ACT_APPT`.

### Finance & Accounting

| Object Code | Abbr |
| --- | --- |
| ACCT_PAY_LEDGR_AC | ACCT_PAY |
| BANK_STATEMENTS | BANK_STMT |
| ENTIT_PROD_VALUATION | ENT_VAL |
| FIXED_ASSETS_XL | FIXED_ASSET |
| MATERIAL_VALUATION | MAT_VAL |
| OPEN_ITMS_PAYABLE | OPEN_AP |
| OPEN_ITMS_RECEIVABLE | OPEN_AR |
| OPEN_OUTGOING_CHEQUE | OPEN_CHQ |
| SERV_PROD_VALUATION | SERV_VAL |

### HR & Payroll

| Object Code | Abbr |
| --- | --- |
| COMPENSATION | COMP |
| EMPL_REPL_CPL | EMPL_CPL |
| EMPL_REPL_FND | EMPL_FND |
| EMPLOYEE | EMPLOYEE |
| EMPLOYEE_CH | EMP_CH |
| EMPLOYEE_JP | EMP_JP |
| JOB | JOB |
| ORG_CENTER | ORG_CENTER |
| PAYR_MASTER_DE | PAYR_DE |
| PAYR_MASTER_US | PAYR_US |
| PAYROLL_MASTER_INTL | PAYR_INTL |
| PERSONNEL_ADMIN | PERS_ADMIN |
| RESPONSIBILITIES | RESP |
| TIME_AND_LABOR_MGMT | TIME_LABOR |

### Manufacturing & Production

| Object Code | Abbr |
| --- | --- |
| ENGINEERING_CHG_ORD | ENG_CHG |
| EQUIPMENT_RESOURCE | EQUIP_RES |
| LABOR_RESOURCES | LABOR_RES |
| PROD_BILL_OF_MAT | BOM |
| PROD_BILL_OF_OPERATN | BOO |
| PROD_MODEL | PROD_MODEL |
| RESOURCE_GROUP | RES_GROUP |

### Purchasing & SRM

| Object Code | Abbr |
| --- | --- |
| OPEN_GOODS_RECEIPT | OPEN_GR |
| PURCHASEORDER | PURCH_ORD |
| PURCHASINGCONTRACTS | PURCH_CONTR |
| SUPPLIER | SUPPLIER |

### Service & Projects

| Object Code | Abbr |
| --- | --- |
| ENTITLEMENT | ENTITLE |
| KNOWLEDGE_BASE | KNOW_BASE |
| PROJECTS | PROJECTS |
| REGISTERED_PROD | REG_PROD |
| SERVICE_AGENT | SERV_AGENT |
| SERVICE_ORDER | SERV_ORD |
| SERVICE_PROD_A2X | SERV_PROD |
| SERVICE_PROD_A2X_ENH | SERV_ENH |
| SERVICE_QUOTE | SERV_QTE |
| SERVICE_REQUEST | SERV_REQ |
| WARRANTY | WARRANTY |

### Supply Chain & Logistics

| Object Code | Abbr |
| --- | --- |
| IDENTIFIEDSTOCK | ID_STOCK |
| INVENTORY | INVENTORY |
| KIT_ITEM_LIST | KIT_ITEM |
| L0_TRANSPORT_LANE | TRANS_LANE |
| L0_TRANSPORT_ZONE | TRANS_ZONE |
| LOCATION_LOA | LOC_LOA |
| LOGISTICS_UNITS | LOG_UNIT |
| MATERIAL | MATERIAL |
| MATERIAL_ENHANCEMENT | MAT_ENH |
| PRODUCT_CATEGORY | PROD_CAT |
| PRODUCT_SPECIFIC | PROD_SPEC |

## Checklist update convention

Workbook sheet `Extraction Checklist` (header row 6, data rows 7–83 in the 77-row checklist):

| Column | Field | Value on success |
| --- | --- | --- |
| A | No. | existing |
| B | Object Code | existing (match key) |
| C | Extraction Object Name | existing |
| D | Module / Category | existing |
| E | Status | `Done` |
| F | Run ID | Run ID created and verified in SAP |
| G | Extracted Date | SAP extracted timestamp with timezone |
| H | Record Count | numeric count from SAP `Number of Extracted Records` |
| I | Owner / PIC | leave unchanged unless user supplies |
| J | Notes / Remarks | metadata note (below) |

Note template for one file:

`File: <filename> | Size: <n> bytes | Extracted: <YYYY-MM-DD HH:MM:SS +TZ> | Downloaded: <YYYY-MM-DD HH:MM:SS +TZ> | SHA-256: <hex>`

For multiple packages, list each file with its own size/time/SHA-256 or use a clearly delimited repeated block.

Workflow status vocabulary from the workbook dropdown: `Pending`, `In Progress`, `Done`, `N/A`, `Failed`. Do not mark `Done` before the file is saved and verified. Record download metadata in Notes so the evidence is traceable locally.
