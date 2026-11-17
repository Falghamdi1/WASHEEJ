# AgentX Riyadh 4th Edition — Opportunity Scoring and Red Team (compressed Stages 2–5)

Date: 15 Nov 2026. Scope: the 10 challenges still open for registration. All scores are **provisional**: judging weights are unpublished, crowding per challenge is unknown, and no challenge owner has confirmed what data it will provide. Differences under about 5 points are not meaningful.

Labels: [F] fact, [I] inference, [H] hypothesis, [U] unknown.

## 1. Weighting

Project-default weights kept unchanged (alignment 10, problem 10, Saudi relevance 5, AI necessity 10, innovation 10, data 10, feasibility 15, demo 10, business value 5, team fit 5, risk/time 10). No adjustment made because official overall weights are not published. Higher risk score = lower risk.

## 2. Ranking

| Rank | Challenge | Track | Score | Evidence quality | Main advantage | Main risk |
|---|---|---|---|---|---|---|
| 1 | STC Bank — Early Detection of Corporate Relationship Decline | Finance | 78 | Medium | Core difficulty is modelling, inside the user's own skill set; outcome is measurable; no niche specialist needed | Synthetic data credibility; "churn dashboard" look; less visual |
| 2 | Riyadh Municipality — Urban Compass | Smart Cities | 67 | Medium | Real public guide PDFs; high Saudi relevance; strong map demo | Spatial applicability data sits behind login; 3D and GIS criteria; conflict claims need an expert to validate; depends on specialists not yet recruited |
| 3 | GEA — Smart personal guide | Entertainment | 65 | Low | Feasible, visual, tourism fit | Most generic space; simulated crowd data |
| 4 | RCRC — Accessible journey | Smart Cities | 64 | Low | Strong human story; criteria reward real agents | No public Riyadh GTFS or station-accessibility data found; hard to validate without users |
| 5 | Savvy Games — Playtesting platform | Entertainment | 63 | Medium | Precisely specified; self-generated data; Steer Studios mentors | Heavy front-end/session-capture build; AI is the smaller part |
| 6 | Cultural Development Fund — Talent matching | Culture | 61 | Low | Clear matching task | Needs a practitioner directory; modest demo |
| 7 | National Center for Events — Event insights | Entertainment | 57 | Low | Tourism-analytics fit | Reads as a report generator; no data |
| 8 | Diriyah Gate — Mud-wall damage mapping | Culture | 56 | Low | Distinctive, visual | No labelled imagery; accuracy "vs specialists" cannot be shown |
| 9 | Alinma — Banking agent | Finance | 54 | Low | Big-name owner | Very broad; compliance; likely crowded |
| 10 | Heritage Commission — Heritage threat monitoring | Culture | 50 | Low | Important problem | Broad scope; hard data |

Score detail (0–10 per dimension: alignment, problem, Saudi, AI, innovation, data, feasibility, demo, business, fit, risk):
- STC Bank: 9, 8, 7, 9, 7, 6, 8, 7, 9, 9, 8
- Urban Compass: 7, 8, 9, 8, 6, 7, 5, 8, 7, 7, 4
- GEA guide: 8, 6, 8, 7, 4, 5, 7, 8, 6, 7, 6
- Accessible journey: 7, 8, 9, 7, 6, 4, 6, 9, 5, 5, 5
- Savvy playtesting: 8, 5, 5, 5, 4, 9, 7, 8, 5, 5, 6
- CDF matching: 8, 6, 7, 7, 5, 4, 7, 6, 5, 6, 6
- NCE events: 7, 5, 7, 6, 4, 4, 7, 5, 5, 7, 6
- DGDA walls: 6, 7, 9, 8, 7, 3, 4, 8, 5, 3, 3
- Alinma: 6, 6, 6, 7, 4, 4, 5, 7, 6, 5, 4
- Heritage: 5, 7, 9, 7, 6, 3, 3, 6, 5, 3, 3

## 3. Evidence gathered today

**STC Bank**
- [F] STC Bank runs business banking: site states 30k+ registered businesses and 100M+ transactions, serving small, medium and large enterprises. https://stcbank.com.sa/en/business
- [F] STC Bank announced a push into corporate lending (reported Apr 2025). https://enterpriseam.com/ksa/2025/04/24/stc-bank-to-launch-full-suite-of-services-later-this-year/
- [F] BCG: corporate banks lose 10–15% of gross revenues to attrition annually. https://bcg.com/publications/2017/financial-institutions-marketing-sales-how-banks-close-back-door-attrition
- [F] Backbase, citing BCG: full relationship exits account for only 1–2% of gross revenue loss; most loss is partial. https://www.backbase.com/blog/the-silent-defection-pattern-reshaping-commercial-banking-relationships
- [F] Prior art: C3 AI Cash Management case reports up to 90 days' warning for 50% of balance attrition at one bank. https://c3.ai/customers/preventing-corporate-customer-churn — classification: **YELLOW** (category exists commercially; differentiation must come from implementation).
- [F] State Bank of Pakistan research: conventional seasonal adjustment gives distorted results where behaviour follows both Gregorian and Hijri calendars. https://www.sbp.org.pk/repec/sbp/wpaper/wp02.pdf
- [F] SAMA publishes weekly point-of-sale data that shows Ramadan shifts by sector. https://www.arabnews.com/node/2634644
- [I] Public SAMA series can calibrate the seasonality of a synthetic corporate-flow simulator ("synthetic clients, real Saudi seasonality").
- [H] Dual-calendar (Hijri + Gregorian) seasonality handling is a defensible Saudi-specific differentiator for the "distinguish normal fluctuations" requirement. Not claimed as novel research.
- [U] Whether STC Bank will share sample data or schemas at the bootcamp; number of teams on this challenge.

**Urban Compass**
- [F] Municipality guides are public PDFs (see Decision Log).
- [F] MOMAH's Urban Maps service already shows building data and building requirements for a selected site, behind login. https://momah.gov.sa/sites/default/files/2025-08/dlyl%20almstkhdm%20lkhdmt%20alkhrayt%20alhdryt%20-%20almstfyd.pdf
- [F] Balady offers map-based inquiry services (e.g. Saudi architecture zones with their guides, land-fencing zones). https://balady.gov.sa/ar/all-products/10470?page=1
- [I] "Which rules apply to this site" is partly served by government tools; the remaining gap is cross-guide conflict analysis. Bulk zone/parcel data is not openly downloadable, so a demo would need hand-digitised areas.

**Accessible journey**
- [U] No public GTFS feed or per-station accessibility dataset for Riyadh found (Dubai publishes one; Riyadh not located).

## 4. Why STC Bank ranks first

1. Its hard part (time-series modelling, change detection, explanation) is something the user can personally own; Urban Compass's hard parts (GIS, 3D, regulatory interpretation) need people not yet on the team.
2. Nobody gets real data, so the field is level, and synthetic data gives known ground truth: detection lead time, false-alarm rate on seasonal dips and comparison with a naive baseline can all be measured and stated as synthetic-benchmark results.
3. Criteria are few and clear: business impact, feasibility, innovation, detection accuracy.
4. Same shape as the MIRSAD concept (risk → consequence → action), which placed third in the 3rd edition.
5. Recruiter signal: applied ML with evaluation, for a bank.

## 5. Red team on STC Bank

| Attack | Honest answer / required change |
|---|---|
| "This is a churn dashboard" | The demo must centre on two clients that look identical on a balance chart: one is Ramadan seasonality (no alert), one is silently moving payroll and collections (alert + explanation + action). |
| "Synthetic data proves nothing" | Say so first. Calibrate seasonality on public SAMA data, publish the simulator, evaluate on held-out scenarios, compare with a rule-based baseline. Never present as real-world validation. |
| "C3 AI and others already do this" | Do not claim a new category. Claim Saudi dual-calendar handling, flow-level explanation, and an RM-ready action. |
| "Where is the agent?" | An investigation agent that, on a detected shift, runs tools (decompose flows, peer comparison, calendar check, product usage), states a cause hypothesis with evidence, and drafts an intervention for RM approval. No autonomous customer contact. |
| "STC Bank's corporate book is young" | Retention matters from the first cohort; ask the owner at the bootcamp which segment they care about. |
| "Less inspiring than accessibility or heritage" | Real risk for an overall top-3 across tracks. Mitigate with a tight story and measured results. |
| Strongest competitor | A team with a finance graduate plus a strong data scientist doing the same thing with better banking realism. Counter: recruit one finance/business member. |

## 6. What could reverse the ranking

- A GIS developer and an urban planner join today → Urban Compass rises.
- STC Bank challenge turns out heavily subscribed, or the owner supplies data that changes the task.
- Organizers confirm the challenge can be changed after registration → lower cost of a wrong provisional pick.

## 7. Status

Recommendation to user: register under STC Bank (Finance and Business track), Urban Compass as fallback. Awaiting user approval. Not a final idea selection; concept detail, prior-art depth and product design follow after approval.
