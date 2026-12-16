<!-- A copy of the client's document "Brief 1: Sales Cycle Primer" (October 8, 2026),
     converted from Word so AI assistants can read it. README.md ("What Brief 1 changed") and
     the project log say how this build covers it. -->

# Brief 1 Sales Cycle Primer

Oct 8, 2026 · @James Partsch

## The stages

**A big B2B deal moves through about six stages, from "someone has a problem we could solve" to signed work, and can drop out at any of them.** Most firms give each stage a percentage, their rough odds of winning, and use it to forecast revenue. The names and percentages vary from firm to firm. This is a common shape, and the one we will use for the brief.

![A deal moves through six stages, and can drop out at any of them](client-brief-1-stages.png)

A deal enters the CRM (the sales system, Salesforce at many firms) at Qualified. Anything before that, such as a hallway conversation or a coffee, usually leaves no record.

**Before Identified, the buyer is already shopping.** Long before any seller notices them, buyers research on their own, and more and more of that starts with AI tools. Forrester's 2026 State of Business Buying says generative AI search is now the starting point for B2B buyers, who then check what they find with colleagues and outside advisors. Very little of this shows up as website visits: Conductor's 2026 benchmark of about 13,800 US websites found AI tools sent just 1.08% of all traffic, and 2.8% for IT companies. Conductor sells software for this kind of AI visibility, so read its numbers with care. Small traffic does not mean small influence, though. An AI answer can shape a buyer's shortlist without anyone ever clicking through to your site. Influence like that is real and almost invisible in the data, which is exactly the problem this brief asks you to work on.

| Stage | What it means | What moves it to the next stage |
| --- | --- | --- |
| Identified (0%) | We believe a company has a problem we can solve. Nobody has talked to them yet | A real conversation where they confirm the problem |
| Qualified (20%) | They confirm the problem, and there is a person who could buy | They agree to dig into a specific need with us |
| Discovery (40%) | Working conversations about one specific need, often with several of their people. Usually unpaid | They ask for a proposal, or issue a formal request for proposal (RFP) |
| Proposal (60%) | We are bidding, often against 3 or 4 firms. They narrow it to 2, then hold a final presentation (orals) | They tell us we won |
| Verbal win (80%) | They have said yes, but nothing is signed. Many firms start counting it in their sales forecast here, but it is not revenue until signed | Contracts signed by both sides |
| Signed (100%) | The contract is signed and work can start | Delivery, and hopefully the next deal |
| Closed lost (0%) | The deal ended, at any stage | Log why. This is the most useful data and the most often skipped |

## Three example journeys

All three are invented. A and B are built from the two journeys described in our meeting and completed end to end. C covers a client the firm already has, because not every deal starts from zero. Use them as seeds: give one to an AI assistant and ask for all the ways it could go wrong.

**Journey A: a partner referral (the fast path, about 7 months)**

Northfield Outfitters, a sportswear brand, has signed a five-year license with a commerce software vendor and needs someone to move its online stores onto it. The software vendor recommends our firm.

- **Month 0. Qualified (20%).** The vendor introduces us. A first call confirms the need and the budget owner.

- **Months 0 to 1. Discovery (40%).** Two weeks of free working sessions with their e-commerce, IT and finance teams. We learn what failed last time.

- **Months 1 to 4. Proposal (60%).** Even with the referral, Northfield's procurement team runs a formal request for proposal. Writing it takes them 4 to 6 weeks. Four firms respond. We make the shortlist of two and present for three hours in a final round, called orals.

- **Month 5. Verbal win (80%).** Two weeks after orals, their head of digital calls: you won.

- **Months 5 to 7. Signed (100%).** Their legal and procurement teams negotiate the master agreement and the statement of work. Here it takes six weeks. Work starts the month after.

What marketing data shows: almost nothing. The referral came from a partner relationship, not a campaign.

**Journey B: a chance meeting at an event (the slow path, about 16 months)**

Our firm pays for a booth at a big industry conference. One of our leaders runs into an executive from Northfield, a former colleague, who mentions a problem with how products get from the warehouse to stores.

- **Month 0. Identified (0%).** A hallway conversation. Nobody writes it down.

- **Month 1. Qualified (20%).** We send a short deck on how we would approach it. The reply: too busy right now.

- **Month 4. Discovery (40%).** We follow up as their planning season starts. They agree to meet. We fly out and meet three people.

- **Months 5 to 7. Proposal (60%).** No formal request for proposal this time. We propose a paid six-week discovery to decide whether to build or buy a tool.

- **Month 7. Verbal win (80%), then Signed (100%) at month 9.** The small discovery is a real win and gets counted. The contracts take two months.

- **Months 9 to 16. The second, bigger deal.** The discovery recommends a year-long project. It goes through its own proposal, verbal and contracting stages, and is signed at month 16.

What marketing data shows: a conference booth line item 16 months before the big deal signed, and no record linking the two. Without the booth, the conversation never happens. But Northfield was not a target account and the meeting was luck, so this counts as a correlation, not proof the conference spend caused the win.

**Journey C: an existing client buying more (the inside path, about 7 months)**

Calder Hollis has done Ridgeline Health's tax work for six years. Ridgeline is not an audit client. The goal is to get Ridgeline to buy the new AI assurance service too.

- **Month 0. Identified (0%).** At a routine tax meeting, Ridgeline's CFO mentions that the board asked about the risks of the AI scheduling tool the company just rolled out. The tax partner makes a note. Nothing goes in the CRM.

- **Month 1. Qualified (20%).** The tax partner introduces one of the AI assurance partners over lunch. The CFO confirms the board wants an outside review. The firm adds an opportunity to Ridgeline's existing account.

- **Months 1 to 2.** The CFO forwards the firm's AI controls research report to the general counsel and the CIO. The CIO attends one of the firm's webinars. Both are campaign touches.

- **Months 2 to 3. Discovery (40%).** A working session with the CIO, the head of security and the general counsel. In parallel, the firm runs its conflict and independence checks. Ridgeline is not an audit client, so they clear in two weeks.

- **Months 3 to 5. Proposal (60%).** No formal request for proposal, because the relationship is trusted. But Ridgeline's policy requires a second quote above $250k, so procurement invites one competing firm.

- **Month 6. Verbal win (80%).** The CFO says yes.

- **Month 7. Signed (100%).** A new engagement letter. Billing and contract terms already exist, so this takes weeks, not months.

What marketing data shows: a report download and a webinar visit from an account that was probably going to buy anyway, because of the tax partner. Did the campaign help, or did it just touch a deal the relationship had already won? That question is the brief in miniature.

**A past client is a different case.** Say Calder Hollis did a project for a company three years ago and the work ended. The CRM still has the account, the contacts and the billing history, which beats starting from nothing. But half those contacts may have left, and the deal starts back at Identified. Your synthetic data should mix all three kinds of account: new, current and past. Each starts from a different stage with different data behind it.

## Calder Hollis vs a typical B2B services deal

The stages are the same. Four things differ for an accounting firm, and they belong in the Calder Hollis synthetic data.

|  | Typical B2B services firm | Calder Hollis |
| --- | --- | --- |
| Who starts it | A partner referral, an event, outreach | Often an existing client. The firm already does their tax or audit work, so a partner who owns that relationship opens the door |
| Before the firm can say yes | Nothing special | The firm must check it is allowed to take the work. Accounting firms run client acceptance, conflict and independence checks before accepting a client or engagement. KPMG describes background checks on new clients and a review of other services it provides "to avoid potential conflicts of independence." If the buyer is an audit client, some advisory work may be off limits entirely |
| The contract | A master services agreement plus a statement of work for each project | An engagement letter that sets the scope, fees and responsibilities |
| Who says yes | The executive who owns the problem, then procurement | Often the CFO, general counsel or audit committee. The general counsel may never have seen the firm's website |

For the brief, this means a Calder Hollis win can stall at the verbal stage for a reason no campaign can touch: the firm's own independence check.

## Correcting a number from our meeting

In our meeting I said that warm relationships with 3 of the 8 people on a buying committee raise the odds of closing by 80%, and that I was not sure how real it was. I checked. I cannot find an original study behind it. It gets repeated widely on sales blogs, but nobody cites a source. Do not build on it.

What is sourced: Forrester's 2026 State of Business Buying says the typical purchase involves **13 internal stakeholders and nine external influencers**, and more for complex purchases. The point I was making still holds. Relationships with several people on that committee matter. But we do not have a trustworthy number for how much they matter, and neither does anyone selling a course on it.

This is the habit the brief asks for: when a figure sounds too clean, find who first published it and whether they sell something it justifies.
