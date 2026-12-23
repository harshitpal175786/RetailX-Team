"""Run WP4 on a WP3 snapshot and compare all results to independent Python aggregates."""

import argparse
import csv
import json
import statistics
import time
from collections import Counter, defaultdict
from contextlib import closing
from decimal import Decimal
from pathlib import Path
from run import connect, statements


def cents(value):
    return int((Decimal(str(value)) * 100).to_integral_exact())


def validate(cur, results):
    def query(sql):
        cur.execute(sql)
        return cur.fetchall()

    cities = dict(query("SELECT store_id,city FROM dim_store"))
    buyers = dict(query("SELECT customer_key,city FROM dim_customer"))
    products = {
        k: (p, c)
        for k, p, c in query("SELECT product_key,product_id,category FROM dim_product")
    }
    revenue, stores, trend, spend, bills, pivot, overall, inventory = [
        Counter() for _ in range(8)
    ]
    active = set()
    cur.arraysize = 2000
    cur.execute(
        "SELECT store_id,customer_key,product_key,net_amount,rx_day_string(date_key) FROM fact_sales"
    )
    for store, customer, key, price, day in cur:
        product, category = products[key]
        city = cities[store]
        amount = cents(price)
        revenue[city, day[:7]] += amount
        stores[store, product] += amount
        trend[day] += amount
        if customer != "0":
            spend[customer] += amount
            bills[customer] += 1
        pivot[category, city] += amount
        active.add((store, day))
        overall[product] += amount
    checks = {}

    def check(n, actual, expected):
        if Counter(actual) != Counter(expected):
            raise ValueError(f"Report {n} differs from independent totals")
        checks[f"report_{n:02}"] = len(results[n - 1][1])

    r = [rows for _, rows in results]
    check(
        1,
        [(a, b, cents(v)) for a, b, v in r[0]],
        [(a, b, v) for (a, b), v in revenue.items()],
    )
    top = []
    for store in cities:
        ranked = sorted(
            [(p, v) for (s, p), v in stores.items() if s == store],
            key=lambda x: (-x[1], x[0]),
        )
        top.extend((store, p, v, i) for i, (p, v) in enumerate(ranked[:3], 1))
    check(2, [(s, p, cents(v), i) for s, p, v, i in r[1]], top)
    daily = []
    running = Counter()
    for (day,) in query(
        "SELECT rx_day_string(date_key) FROM dim_date ORDER BY date_key"
    ):
        month = day[:7]
        if day in trend:
            running[month] += trend[day]
        daily.append((month, day, trend.get(day), running.get(month)))
    check(
        3,
        [
            (
                m,
                str(d)[:10],
                None if x is None else cents(x),
                None if v is None else cents(v),
            )
            for m, d, x, v in r[2]
        ],
        daily,
    )
    totals = Counter()
    people = Counter()
    for k, v in spend.items():
        totals[buyers[k]] += v
        people[buyers[k]] += 1
    check(
        4,
        [(c, k, cents(v)) for c, k, v, _ in r[3]],
        [
            (buyers[k], k, v)
            for k, v in spend.items()
            if v * people[buyers[k]] > totals[buyers[k]]
        ],
    )
    for city, _, _, avg in r[3]:
        if abs(float(avg) * 100 - totals[city] / people[city]) > 0.0001:
            raise ValueError("Incorrect average")
    check(5, r[4], [(k, v) for k, v in bills.items() if v > 5])
    quarters = Counter()
    for (city, month), v in revenue.items():
        quarter = month[:4] + "-Q" + str((int(month[5:]) - 1) // 3 + 1)
        quarters[quarter, city] += v
        quarters[quarter, "ALL"] += v
        quarters["ALL", "ALL"] += v
    check(
        6,
        [(q, c, cents(v or 0)) for q, c, v in r[5]],
        [(q, c, v) for (q, c), v in quarters.items()] or [("ALL", "ALL", 0)],
    )
    labels = results[6][0][1:]
    if not set(cities.values()).issubset({s.title() for s in labels}):
        raise ValueError("Extend city pivot")
    check(
        7,
        [(row[0], *[cents(x) for x in row[1:]]) for row in r[6]],
        [
            (cat, *[pivot[cat, c.title()] for c in labels])
            for cat in {k[0] for k in pivot}
        ],
    )
    delivered = {f for (f,) in query("SELECT filename FROM rx_files WHERE schema_ok=1")}
    gaps = [
        (s, d, "NO_ACCEPTED_SALES" if f"sales_{d}.csv" in delivered else "MISSING_FILE")
        for s, opened in query("SELECT store_id,rx_day_string(opened) FROM dim_store")
        for _, d, _, _ in daily
        if d >= opened and (s, d) not in active
    ]
    check(8, [(s, str(d)[:10], status) for s, d, status in r[7]], gaps)
    for s, k, v in query(
        "SELECT store_id,product_key,quantity_delta FROM fact_inventory"
    ):
        inventory[s, products[k][0]] += v
    check(9, r[8], [(s, p, v, int(v < 0)) for (s, p), v in inventory.items()])
    second = sorted(set(overall.values()), reverse=True)[1:2]
    check(
        10,
        [(p, cents(v), pos) for p, v, pos in r[9]],
        [(p, v, 2) for p, v in overall.items() if v in second],
    )
    return dict(
        rows=checks,
        net=str(Decimal(sum(overall.values())).scaleb(-2)),
        negative_positions=sum(v < 0 for v in inventory.values()),
        missing_delivery_days=sorted({d for _, d, c in gaps if c == "MISSING_FILE"}),
    )


def benchmark(cur, optimized):
    baseline = statements("analytics/before_no_sales.sql")[0]
    queries = {"before": baseline, "after": optimized}
    timings = defaultdict(list)
    plans = {}
    for name, stmt in queries.items():
        cur.execute("EXPLAIN QUERY PLAN " + stmt)
        plans[name] = [row[-1] for row in cur]
    for iteration in range(4):
        output = {}
        for name in list(queries) if iteration % 2 == 0 else list(reversed(queries)):
            start = time.perf_counter()
            cur.execute(queries[name])
            output[name] = Counter(cur.fetchall())
            if iteration:
                timings[name].append(round((time.perf_counter() - start) * 1000, 3))
        if output["before"] != output["after"]:
            raise ValueError("Tuning changed the results")
    return dict(
        query=8,
        engine="SQLite",
        same_rows=True,
        plans=plans,
        measurements_ms=timings,
        median_ms={k: statistics.median(v) for k, v in timings.items()},
    )


def run_reports(db, out, oracle=False):
    cur = db.cursor()
    if not oracle:
        cur.execute("PRAGMA query_only=ON")
    sql = statements("analytics/analytical_queries.sql")
    if len(sql) != 10:
        raise ValueError("Expected ten reports")
    results = []
    for stmt in sql:
        cur.execute(stmt)
        results.append(([c[0].lower() for c in cur.description], cur.fetchall()))
    summary = validate(cur, results)
    summary["engine"] = "Oracle" if oracle else "SQLite"
    out.mkdir(parents=True, exist_ok=True)
    if not oracle:
        (out / "plans.json").write_text(json.dumps(benchmark(cur, sql[7]), indent=2))
    for i, (header, rows) in enumerate(results, 1):
        with (out / f"report_{i:02}.csv").open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(header)
            writer.writerows(rows)
    (out / "validation.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--work", type=Path, required=True)
    cli.add_argument("--oracle", action="store_true")
    args = cli.parse_args()
    if not args.oracle and not (args.work / "offline.db").is_file():
        cli.error("Provide a WP3 work folder")
    with closing(connect(args.oracle, args.work)) as db:
        run_reports(db, args.work / "wp4", args.oracle)
