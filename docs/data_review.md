# Data review

Swetha, December 2026

I loaded two datasets into the warehouse and went through the cleaning
report before using either of them. Notes and decisions below.

| Source | Rows in | Rows out | Dates |
| --- | --- | --- | --- |
| Celestial Coffee Bar (synthetic) | 213,835 | 212,598 | Jul 2024 to Dec 2025 |
| Online Retail II (UCI) | 1,067,371 | 1,021,128 | Dec 2009 to Dec 2011 |

## Celestial Coffee Bar

This is the dataset I generated with planted problems, so I mainly used it
to check that the cleaning rules work. They caught all of them: 639 duplicate
rows, 598 lines at $0 (staff drinks) and 319 refunds.

- Duplicates and $0 lines are removed. Staff drinks aren't sales.
- Refunds stay in as negative lines flagged with is_return, so I can still
  report gross revenue, refunds and net revenue separately.
- About 55% of rows have no loyalty id. That's expected since not every
  customer is in the loyalty program. Customer counts only cover members.

## Online Retail II

This is real data from a UK online gift shop, so there were actual
decisions to make.

**Duplicates (34,335 rows, about 3%)**
These match on every column, down to the invoice and the minute, so I'm
treating them as duplicate records and removing them. A few might be real
repeat scans, but there's no way to tell from the data. If so, totals could
be slightly understated.

**Postage, fees and adjustments (5,980 rows)**
Removed. I'm defining revenue as product sales. Postage is shipping, and
the fees and adjustments are accounting entries, not things a customer
bought. I can add shipping income as its own metric later if it's needed.

**Currency**
Everything here is in British pounds, not dollars. Nothing in the
warehouse records that right now, which means the agent could easily say
"$19.6M" instead of "£19.6M". I'm going to add a currency field per source.

**Missing customer ids (226,965 rows, about 22%)**
Keeping these. They're still real sales and count toward revenue and
orders. Anything customer-based, like unique customers or repeat rate,
will only reflect identified customers, and answers should say that.

**Other things I noticed**
- 17,914 cancellation lines. Kept and flagged as returns, same as the
  Celestial refunds.
- A lot of this retailer's customers are wholesalers, so orders are much
  bigger than you'd see at a typical small shop.

## To do

- [ ] Add a currency field per source
- [ ] Make sure customer-based answers mention that anonymous orders aren't included