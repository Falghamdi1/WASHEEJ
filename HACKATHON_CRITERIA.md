# AgentX Riyadh 4th edition — Verified competition requirements and rubric

Re-checked against the official site on **16 Nov 2026**. Labels: **[F]** verified on the official site · **[I]** inference · **[U]** not published.

## 1. Event
- **[F]** هاكاثون agentX للذكاء الاصطناعي للتوظيف وحلول الأعمال — النسخة الرابعة، الرياض (agentX AI Hackathon for Recruitment and Business Solutions, 4th edition, Riyadh). Strategic partner: Ministry of Communications and Information Technology (MCIT). Source: https://www.agentx.sa/
- **[F]** Free to enter; MCIT-accredited certificates; about **100 expected job opportunities** through hiring partners; the team keeps full rights to its idea and project.

## 2. Timeline [F] (homepage, 16 Nov 2026)
| Stage | Date |
|---|---|
| Registration | 1–16 Nov |
| Round-1 qualifiers announced | 17 Nov |
| Round 1: bootcamp (virtual), includes prototype development | 18–20 Nov |
| Round-1 delivery of the solution | 21 Nov |
| Round-2 (onsite) qualifiers announced | 24 Nov |
| Round 2: onsite in Riyadh — present final solutions, direct competition; business exhibition | 28–30 Nov |
| Closing ceremony (onsite) | 1 Dec |

## 3. Eligibility and team [F]
- Saudi nationals who are recent graduates or job seekers: «المشاركة متاحة فقط لحديثي التخرج أو الباحثين عن عمل».
- «ويُشترط ألا يكون المشارك على رأس عمل وألا يكون مسجّلًا في التأمينات الاجتماعية» (terms page). The homepage repeats the social-insurance condition.
- Knowledge of AI and its applications (data analysis, software development or related design) is expected.
- Teams of **3–5** including the leader; no individual entries; **one idea per team**. Each member must confirm the emailed invitation.
- No withdrawal after final acceptance. Any violation of the terms leads to disqualification; the organiser may request verification documents.
- The user has stated he checked and is eligible (recorded in `docs/project_record/00_Decision_Log.md` as his own determination, not an organiser ruling).

## 4. Prizes [F]
SAR 60,000 total: 1st SAR 30,000 · 2nd SAR 20,000 · 3rd SAR 10,000. **[I]** Prizes appear to be overall, not per track (in the 3rd edition three winners came from 30 projects across tracks).

## 5. Our track and challenge [F]
- **Track:** الذكاء الاصطناعي في القطاع المالي والأعمال (AI in the Financial and Business Sector). Track summary on the site: build innovative solutions to financial and business challenges, using AI to improve financial services, raise business efficiency and support decision-making.
- **Challenge owner:** STC Bank. **Title:** *Early Detection of Corporate Relationship Decline.*
- Source: https://www.agentx.sa/pages/finance (challenge panel), captured in `assets/reference_screenshots/agentx_stc_bank_challenge_panel_2026-11-16.png`.

### 5.1 Official challenge text (verbatim, 16 Nov 2026)
**Overview**
> A corporate customer can remain on the bank's books while progressively moving its day-to-day financial activity elsewhere.
>
> Shifts in payment flows, collections, operating balances, and product usage may signal that the bank is losing its role in the customer's business before the relationship is formally at risk. However, these changes can be difficult to distinguish from normal business seasonality.
>
> Without an early understanding of what is changing and why, banks risk intervening only after transaction flows, revenue, and opportunities to deepen the relationship have already moved elsewhere.

**Ready for the Challenge?**
> Develop an AI-powered solution that helps banks identify early signs of declining corporate customer relationships, with the ability to:
> - **Identify Activity Shifts:** Detect changes in payment flows, collections, operating balances, and product usage.
> - **Distinguish Normal Fluctuations:** Differentiate signs of relationship decline from normal business seasonality.
> - **Understand the Changes:** Identify what is changing in the customer's financial activity and why.
> - **Enable Timely Actions:** Support relevant interventions to retain and grow the corporate banking relationship.

**Criteria**
> - **Business Impact:** Potential to improve customer retention.
> - **Feasibility & Scalability:** Ease of implementation and expansion.
> - **Innovation & Creativity:** Originality of the proposed solution.
> - **AI Effectiveness:** Accuracy in detecting relationship decline.

- **[F]** No data is provided on the panel. No weights are given for the four criteria.

## 6. Rubric: what is and is not published
| Item | Status |
|---|---|
| Challenge criteria (the four above) | **[F]** published, unweighted |
| Overall judging criteria and weights | **[U]** not published. The terms describe an independent jury in two stages (preliminary and final) using "specific criteria" |
| Round-1 deliverable format | **[U]** The homepage says "delivery of the solution" on 21 Nov; the terms mention submitting ideas, projects and CVs. Expect details at the bootcamp |
| Track-level criteria | **[U]** The track page has a criteria heading with no content |
| Judges and mentors by name | **[U]** not published (site states 45+ mentors) |

## 7. Other rules [F]
- Work must be original; no unlicensed tools or unauthorised trial versions.
- IP stays with participants; winners grant the organiser a non-exclusive licence; solutions may not be shared with third parties without written approval.
- Registration form asks for: track, challenge, team name, short solution description, technologies, requirements, member details, file upload(s), terms consent.

## 8. How Washeej maps to the four criteria
| Criterion | How Washeej answers it | Evidence we can show |
|---|---|---|
| Business Impact | Earlier, better-aimed RM conversations; ranks alerts by revenue at risk; avoids wasted Ramadan calls | Synthetic benchmark: false alerts inside vs outside Ramadan/Eid; McKinsey switching rates for context. **No ROI claimed** |
| Feasibility & Scalability | Simple regression and rules plus one agent; schema adapter; runs on the bank's own data | Working offline demo; schema adapter |
| Innovation & Creativity | Four-way diagnosis (incl. "no alert" and INCONCLUSIVE); Saudi dual-calendar baseline; deterministic evidence gate | Live judge-chosen scenario; gate blocking an unsupported claim |
| AI Effectiveness | Detection and correct-cause rates against lag-52 and Gregorian-only baselines | Synthetic benchmark, labelled as such; real-data calendar test (`DATA_SOURCES.md` §3.7) |

## 9. Sources
https://www.agentx.sa/ · https://www.agentx.sa/pages/finance · https://www.agentx.sa/pages/terms · https://www.agentx.sa/pages/reg — full register in `RESEARCH_AND_REFERENCES.md`.
