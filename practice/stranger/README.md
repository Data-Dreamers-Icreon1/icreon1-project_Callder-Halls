# A stranger's exports

A second, small synthetic data set for testing the intake on files we did not design it for: three fictional
companies, five files named the way HubSpot, Salesforce and a spreadsheet would name them, with their own
headings ("Company name", "Deal Stage", "Close Date", "Amount (USD)", "Activity Type", "Logged", "Entered"),
their own words ("Meeting - Discovery", "Call", "Proposal Sent", "Closed Lost") and one US-style date.
The company file names an owner ("Company owner") for two of the three companies, so those two show up for
that account leader after sign-in, and the third is seen by management only.
The notes are written in other words than the phrase list knows, so with the AI off all four are missed on
purpose, and with the AI on they are the AI reader's job.

Run it with `python -m calder_abm.intake practice/stranger` or from the dashboard's Open data page.
`tests/test_intake.py` checks what it must produce. Synthetic data only.
