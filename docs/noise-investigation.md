# Noise complaint investigation

The first v2 release adds one repeatable investigation to the web page and
CLI. Choose a calendar year, rank NYC boroughs by 311 noise complaints, and
see how the ranking changes when the leading borough's two most-reported
addresses are excluded.

Use DuckDB over the local 311 snapshot. Count requests whose complaint type
starts with Noise and whose creation date falls in the selected year. Group
street addresses by borough after trimming and uppercasing them. Leave missing
addresses in the counts and exclude requests without a recognized borough.
Show ties and break them alphabetically when selecting the borough to test.
Use the same scale for the before and after chart. Include exact counts,
the two address groups, the observed dates, source, database load timestamp,
and runnable SQL.

The result measures sensitivity to two address groups in 311 data. Complaint
volume measures reporting activity. It cannot establish how noisy a borough
is or who filed the complaints.

Check the workflow on the December 13 snapshot and on fixtures for leader
changes, ties, missing addresses, and incomplete date coverage. A general
investigation agent and a held-out benchmark across other subjects are
follow-up work.
