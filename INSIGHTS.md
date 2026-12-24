# Business insights and recommendations

**To:** Heads of Growth, Product, Payments Operations, Engineering and Finance
**Scope:** 12 months (Dec 2025 – Nov 2026) · 20,000 customers · 753,170 payment attempts · 26 cities in 16 states
**Data:** simulated (see README); the methods carry over to real data, the exact numbers do not.

## Summary

TPV grew from ₹0.65 Cr in December 2025 to ₹12.4 Cr in November 2026, and monthly active customers grew from 889 to 9,993. The growth is real, but three things put it at risk:

1. **The Mar–May cashback campaign bought customers who did not stay.** It cost ₹33.6 lakh in cashback against ₹14.2 lakh in fee revenue (a net loss of ₹19.3 lakh), and only 14% of its users still paid with us in October–November, against 54% of users who joined in the same months through other channels.
2. **Failed payments drive customers away.** One partner bank's UPI failure rate hit 23% in August (normal is about 4%). Customers who hit 3 or more failures that month were 17 points less likely to still be active in Oct–Nov (63% vs 79%).
3. **A third of TPV sits with customers who are drifting.** The At-risk segment is 22% of customers and 30% of TPV, and its typical customer has not paid in 99 days.

## Recommendations

| # | Finding ("so what?") | Recommendation | Owner |
|---|---|---|---|
| 1 | **High-value customers carry the business.** 27% of customers produce 56% of TPV; the top 10% alone produce 41%. | Protect them with service, not discounts: priority support, faster dispute resolution, and premium card/BNPL offers. Track their monthly retention as a top-line KPI. | CRM, Product |
| 2 | **The At-risk segment is the biggest recoverable value.** 4,127 customers who used to pay often (median 41 payments) have gone quiet. Among last summer's top-quartile spenders, 1,074 stopped completely and 731 cut spend by more than half: ₹7.3 Cr of quarterly TPV lost. | Run a win-back campaign on the top 500 by value at risk (₹2.7 Cr, list in `outputs/segmentation/retention_targets_top500.csv`). Hold out 50% as a control group so the lift can be measured. | CRM |
| 3 | **Cashback buys trial, not loyalty.** Campaign users have 3.6× the churn odds of organic users even after controlling for activity, KYC and failures. Referral users bring ₹64,436 lifetime TPV each, more than twice campaign users (₹30,027), and 75% are still active. | Move cashback budget into the referral programme. If cashback is used again, pay it on the 5th payment in month 2, not the 1st payment. | Growth, Finance |
| 4 | **Reliability is a growth metric.** Each +10 percentage points in a customer's failure rate raises churn odds 1.9×. 36% of failures are technical (bank down, timeout), which we can influence; 64% are user-side (insufficient balance, wrong PIN). | Per-bank failure-rate alerting (for example, above 8% for 30 minutes), automatic suggestion of another linked bank or method after a failed UPI payment, and a goodwill note to customers with 2+ failures in a week. | Payments Ops, Product |
| 5 | **Breadth drives spend.** Each extra merchant category a customer uses goes with 28% higher monthly spend (OLS, controlling for city tier, age, KYC, channel, device). Frequent users pay often but small (median ₹15,395 total). | Cross-category nudges after a customer's 3rd payment in one category (for example, Grocery users to Recharge & Bills, Food users to Entertainment). | Product, Growth |
| 6 | **Volume is not profit.** Electronics, Travel and Fashion are 59% of TPV but 83% of fee revenue. Grocery has the most transactions (144,554) but 2% of revenue; P2P earns nothing. | Prioritise merchant partnerships in high-fee categories; treat Grocery and P2P as habit-building products, not revenue lines. | Merchant team, Finance |
| 7 | **Demand is predictable, so plan for it.** 27% of attempts happen between 7 and 10 pm. Sunday is 23% above an average day and Monday 16% below. Salary days (1st–5th) run 15% above average and month-end 11% below. The festive season lifted daily TPV 34–42% in every category. | Provision for about 4,550 attempts on peak days through January (80% upper bound of the forecast). Schedule bank-side maintenance for Monday–Wednesday mornings and never on the 1st–5th. Time campaigns for salary days and the festive season. | Engineering, Payments Ops |
| 8 | **Tier 2/3 cities are the growth engine.** Active customers grew 75% half-on-half in Tier 3 and 62% in Tier 2, against 40% in Tier 1. They spend less per payment (₹825 in Tier 3 vs ₹1,489 in Tier 1) and use UPI for 82% of payments. | Build Tier 2/3 growth around UPI-first, low-ticket daily use cases (bills, recharge, grocery) and regional-language onboarding. | Growth, Product |

## Forecast for capacity planning

A calendar regression (trend + weekday + salary days + month-end + festive season) beat seasonal-naive and Holt-Winters models on a 28-day hold-out test: **MAPE 4.7%** against 23.1% and 32.6%. The other two failed because the festive season ended inside the test window and they carried festive-level volume forward.

| Horizon | Forecast attempts | Avg per day | Peak day (80% upper bound) |
|---|---:|---:|---|
| Next 30 days | 95,073 | 3,169 | 5 Dec 2026 (4,245) |
| Next 60 days | 193,224 | 3,220 | 3 Jan 2027 (4,542) |
| Next 90 days | 296,007 | 3,288 | 3 Jan 2027 (4,542) |

The underlying trend is about +3% a month. The next 90 days are forecast flat (+0.9%) against the last 90 because the last 90 included the festive peak.

## Caveats

- **Simulated data.** Built to behave like an Indian payments app, with the patterns described in the README.
- **Revenue is approximate.** It uses an assumed merchant fee per category. In India, UPI merchant payments carry zero MDR, so a real UPI-led app earns more from cards, wallets, lending, merchant devices and ads than this model shows.
- **Association, not causation.** The regressions show which factors go together with churn and spend. The 50% holdout in recommendation 2 is how to measure what an action actually causes.
