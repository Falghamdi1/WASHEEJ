# Foreign datasets: are they useful for WASHEEJ? (assessment, 17 Nov 2026)

Labels: **[F]** verified fact · **[I]** inference · **[U]** unknown.

Saudi bank data is not available to us, so we looked for public foreign data that is real (not invented) and close to our problem. Two were downloaded, checked and tested. Three more are listed at the end but not downloaded.

## 1. Berka / PKDD'99 Czech bank: `data/external/berka_pkdd99/`

**What it is [F]:** real, anonymized records from a Czech bank, 1993–1998, released for the PKDD'99 Discovery Challenge. 4,500 accounts, 5,369 clients, 1,056,320 transactions, 6,471 standing orders, 682 loans (with repayment status), 892 cards and 77 district profiles. All 8 tables match the official row counts.

**Why it matters for us:** it is the closest public thing to a real bank ledger, and its tables line up with our planned synthetic ledger and with four of our six signal families:

| Our signal family | Berka field |
|---|---|
| Money in vs money out | `trans.type` (credit / debit), `amount`, `balance` |
| Product usage | `order` (standing orders), `loan`, `card` |
| Transfer destinations | `trans.operation` = transfer to another bank, plus `bank` (partner bank code) |
| Counterparties | `trans.bank` + `trans.account`, `order.bank_to` + `account_to` |
| Sector peers | ✗ (district demographics only) |
| Calendar | ✓ dates, but Czech calendar |

**What the tests found** (`code/external/berka_panel.py`, output in `data/processed/analysis_results/berka_checks_output.txt`):
- **Seasonality exists in real bank data [F]:** average inflow per account is about 20% above normal in June and December (index 1.21 and 1.20) and flat in other months. [I] Most likely Czech mid-year and year-end bonus payments. It shows that each bank and country has its own calendar spikes, which supports a calendar check that learns from the bank's own history.
- **Real base rate of decline [F]:** of 3,593 accounts open since before 1997, 8.1% had money coming in fall by 30% or more year on year (H2 1998 vs H2 1997), and 5.7% fell by 50% or more. The median account didn't change. This is a realistic share to use when setting how many synthetic clients are in decline.
- **A simple "money in dropped" rule did not identify clients in trouble [F]:** among 210 running loans, clients in debt (status D, n=28) did not show falling inflow compared with healthy ones (C, n=182). Their median inflow actually rose. Declining accounts also did not send a larger share of their money to other banks.
  - [I] This argues *for* WASHEEJ's design: a drop on its own does not explain itself, so the system has to check several signals before naming a cause.
  - [I] It also warns that our signals are untested on real data, and that Berka has no label for "client moved to another bank".

**Limits [F]:** individuals and households, not corporate clients. Czech koruna, 1990s. No label for relationship loss. **Licence [U]:** neither the original challenge page nor the database host states terms of use. The dataset has been used freely in research for 25 years, but say "public research dataset, terms not stated" rather than assuming a licence.

**Verdict: useful as a real ledger template and for calibration, not as proof.** Use it to:
1. design the synthetic ledger's table and field structure;
2. set realistic noise levels and the share of declining clients;
3. show judges "we checked the idea on real bank data." Report the honest result: drops are common and need investigation, and simple rules don't work.

## 2. UCI Online Retail II (UK wholesaler): `data/external/uci_online_retail_ii/`

**What it is [F]:** every transaction of a UK online gift-ware retailer from 1 Dec 2009 to 9 Dec 2011, 1,067,371 rows; UCI states many of its customers are wholesalers. Licence **CC BY 4.0**; cite: Chen, D. (2012). *Online Retail II* [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D

**Why it matters for us:** it is real data on **business customers whose activity declines and who then leave**, which is the shape of our problem seen from the supplier's side instead of the bank's. It has a natural outcome label (did the customer stop buying?).

**What the tests found** (`code/external/retail_panel.py`, output in `retail_checks_output.txt`):
- **Strong seasonality [F]:** monthly sales run from 0.62× to 1.63× the average, with a September–November peak in both years. This is a clean example of a "seasonal drop" a detector must not flag.
- **An early drop predicts leaving [F]:** among customers still buying in Jan–May 2011, those whose purchases fell more than 50% year on year stopped buying altogether in Jun–Nov 2011 **26%** of the time, versus **17%** for flat customers. The difference is +9 points, permutation p = 0.006. This is real evidence that a sustained year-on-year drop is an early warning of losing a customer, which is the core idea of the STC Bank challenge.
- **Customer-level activity is very noisy [F]:** even customers who were stable year on year have a median month-to-month coefficient of variation of 1.72. [I] Single-month alerts would be mostly false alarms; persistent-breach logic is needed.

**Limits [F/I]:** a supplier, not a bank; purchases, not banking flows. No products, transfers or balances, so it supports the *detection* stage but not the *diagnosis* stage. The data spans only two years, so only one year-on-year comparison is possible. The file is the official workbook re-hosted on GitHub; its content matches UCI's description (two sheets, 1,067,371 rows, same dates), but it was not byte-compared with UCI's copy, which the sandbox cannot reach.

**Verdict: useful, and the stronger of the two for the pitch.** It is the only real dataset we have where "activity dropped" can be checked against "customer actually left". It gives us one honest, real-data number for the detection stage.

## 3. Not downloaded (and why)

| Dataset | What it is | Fit | Why not included |
|---|---|---|---|
| IBM Transactions for AML (AMLworld), NeurIPS 2023 | Synthetic multi-bank world of individuals **and companies**, with transfers, wires, ACH and cheques | Good for counterparty and transfer-destination patterns | Synthetic; built for money-laundering labels; smallest version is about 5M rows on Kaggle, which the sandbox cannot reach |
| J.P. Morgan AI Research synthetic data | Synthetic customer-journey, AML and payments data | Customer-journey events are relevant | Available on request only |
| PaySim | Synthetic mobile-money transactions | Weak | Consumer mobile money, fraud labels |

## Overall
With these two datasets, the data score moves from about **3/10 to about 4/10** [I]. We now have real ledger structure and a real early-warning result, but still no corporate banking client data and no relationship-loss label from a bank. The plan stays the same: synthetic STC-style ledger, calibrated with the Saudi sector seasonality and these real-world base rates, and clearly labelled.
