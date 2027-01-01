# What drove the Upper West Side’s drop in noise complaints?

Helicopter complaints accounted for **96% of the net drop** in 311 noise
reports in the Upper West Side ZIP group. From 2024 to 2025, total noise
reports fell 28%, from 26,841 to 19,265. Helicopter reports fell from
14,820 to 7,531, a drop of 7,289 out of 7,576 fewer noise reports overall.

The neighborhood run used GPT-6.1 Terra in agent mode. We checked its
totals independently in DuckDB and broke down the Upper West Side decline
by complaint type. The counts measure reports filed with 311.
[NYC 311 data](https://data.cityofnewyork.us/d/erm2-nwe9) · [December 13, 2026 snapshot](grader-replay.md)

## How much did two addresses matter?

In 2025, the two most-reported addresses accounted for 4.50% of noise
reports in Astoria, 2.42% on the Upper West Side, and 3.80% in Hell’s Kitchen.
In the borough demo, two Bronx addresses accounted for **44.4%** of the
borough’s reports (123,785 of 278,958). Excluding them moved the Bronx from
first to third with 155,173 reports. Brooklyn moved to first with 200,007.

| ZIP group | Incident ZIP codes |
|---|---|
| Upper West Side | `10023`, `10024`, `10025` |
| Astoria | `11102`, `11103`, `11105`, `11106` |
| Hell’s Kitchen | `10018`, `10019`, `10036` |

These ZIP groups approximate neighborhood boundaries. The Hell’s Kitchen
group includes parts of Midtown.

## Run the SQL

Run both queries against the project's DuckDB database. To build it from NYC
Open Data, run `uv run nyc-agent load --since 2024-01-01`. Counts may change
with source updates. [Data and setup](../README.md#the-data)

### Upper West Side trend

```sql
SELECT year(created_date) AS report_year,
       count(*) AS noise_reports,
       count(*) FILTER (WHERE complaint_type = 'Noise - Helicopter') AS helicopter_reports
FROM service_requests
WHERE created_date >= DATE '2024-01-01'
  AND created_date < DATE '2026-01-01'
  AND incident_zip IN ('10023', '10024', '10025')
  AND complaint_type ILIKE 'noise%'
GROUP BY report_year
ORDER BY report_year;
```

### Address concentration and borough rankings

Group addresses by area, ignoring case and outer spaces. Keep blank and
missing addresses in the baseline totals. The borough rerun excludes the
top two address groups only in the borough that led the baseline ranking.

```sql
WITH noise AS (
    SELECT borough,
           CASE
               WHEN incident_zip IN ('10023', '10024', '10025') THEN 'Upper West Side'
               WHEN incident_zip IN ('11102', '11103', '11105', '11106') THEN 'Astoria'
               WHEN incident_zip IN ('10018', '10019', '10036') THEN 'Hell''s Kitchen'
           END AS zip_group,
           nullif(upper(trim(incident_address)), '') AS address
    FROM service_requests
    WHERE created_date >= DATE '2025-01-01'
      AND created_date < DATE '2026-01-01'
      AND complaint_type ILIKE 'noise%'
), by_address AS (
    SELECT area_type, area, address, count(*) AS reports
    FROM noise
    CROSS JOIN LATERAL (
        VALUES
            ('ZIP group', zip_group),
            ('Borough', CASE WHEN borough IN (
                'BRONX', 'BROOKLYN', 'MANHATTAN', 'QUEENS', 'STATEN ISLAND'
            ) THEN borough END)
    ) AS areas(area_type, area)
    WHERE area IS NOT NULL
    GROUP BY area_type, area, address
), totals AS (
    SELECT area_type, area, sum(reports) AS reported,
           coalesce(sum(reports) FILTER (WHERE address IS NOT NULL AND address_rank <= 2), 0) AS top_two
    FROM (
        SELECT *, row_number() OVER (
            PARTITION BY area_type, area ORDER BY (address IS NULL), reports DESC, address
        ) AS address_rank
        FROM by_address
    )
    GROUP BY area_type, area
), adjusted AS (
    SELECT *, CASE WHEN area_type = 'Borough' AND row_number() OVER (
        PARTITION BY area_type ORDER BY reported DESC, area
    ) = 1 THEN reported - top_two ELSE reported END AS after_exclusion
    FROM totals
)
SELECT area_type, area, reported, top_two,
       round(100.0 * top_two / reported, 2) AS top_two_pct,
       CASE WHEN area_type = 'Borough' THEN rank() OVER (
           PARTITION BY area_type ORDER BY reported DESC
       ) END AS borough_rank,
       CASE WHEN area_type = 'Borough' THEN after_exclusion END AS borough_after_exclusion,
       CASE WHEN area_type = 'Borough' AND max(after_exclusion) OVER (PARTITION BY area_type) > 0
           THEN rank() OVER (PARTITION BY area_type ORDER BY after_exclusion DESC)
       END AS borough_rank_after_exclusion
FROM adjusted
ORDER BY area_type, reported DESC, area;
```

To see the borough comparison in the app, select **Investigate** or run
`uv run nyc-agent investigate-noise --year 2025`.
