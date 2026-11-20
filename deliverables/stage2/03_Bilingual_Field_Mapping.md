# 03: Bilingual field mapping

**Data:** SYNTHETIC.

**Files:**
- `03_Bilingual_Field_Mapping.csv` has one row per source field (74). Columns: workbook sheet, source field, the Arabic header label, internal table and field, type, unit, role (`input` / `restricted` / `truth` / `ui_example`), note, and the workbook's own Arabic description and allowed values.
- `03_Bilingual_Value_Codes.csv` has every Arabic category value next to its English code (96 values in 18 lists).

Both files are UTF-8 with BOM, so they open in Excel with Arabic intact.

## Rules

1. **English identifiers inside the code are stable.** They come from the English ID already in brackets in every workbook header, for example `متوسط الرصيد (avg_balance)`.
2. **Arabic is kept everywhere.**
   - Header labels: `field_map.csv`.
   - Category values: a parallel `<field>_ar` column, for example `sector_ar = تجزئة`.
   - Interaction text: `events.text_ar`, unchanged.
3. **Nothing is renamed destructively.** The workbook is read-only; the mapping is a separate table.
4. **Category codes are matched by position against the workbook's own lists sheet**, and the loader stops if the list lengths differ. A typo cannot silently mis-map a value.
5. **Arabic text is never translated for the pipeline.**
   - The classifier works on a separate normalised matching form (diacritics removed, alef/yaa/taa-marbuta unified, Arabic-Indic digits to ASCII), and the original stays for evidence and audit.
   - The UI shows the original text right-to-left (`dir="rtl"`), next to WASHEEJ's reading of it.

## Main fields

| Sheet | Arabic label | Source field | Internal field | Role |
|---|---|---|---|---|
| العملاء | معرّف العميل | client_id | customer_id | input |
| العملاء | القطاع | sector | sector (+ sector_ar) | input |
| العملاء | الشريحة | segment | size_band | input |
| المنتجات | نوع المنتج | product_type | product_code | input |
| المنتجات | سبب الإغلاق | close_reason | close_reason | **truth** (answer key) |
| اللقطة الشهرية | قيمة الداخل | inflow_amount | inflow_amount | input |
| اللقطة الشهرية | تحويلات لحسابات الشركة في بنوك أخرى | self_transfer_out_amount | own_transfer_out_other_banks | input (ownership assumed) |
| اللقطة الشهرية | عدد موظفي الرواتب | payroll_employees | payroll_employees | input |
| اللقطة الشهرية | نسبة استخدام الحد | utilization_pct | utilization (0–1) | input |
| الأحداث والتفاعلات | النص | text | text_ar | input (verbatim) |
| الأحداث والتفاعلات | المشاعر - مخرجات AI | ai_sentiment | sentiment_workbook | **restricted** (generator constant) |
| التسميات | تراجع خلال 90 يوم - الهدف | decline_next_90d | decline_next_90d | **truth** |
| التسميات | شهر بدء التراجع | decline_start_month | change_onset_month | **truth** |
| التنبيهات | (all 17) | … | alerts_sim_hidden.* | ui_example |

The CSV has the other 60 fields.
