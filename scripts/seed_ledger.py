import csv
import random
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from faker import Faker

SEED = 42
START_DATE = date(2025, 1, 1)
END_DATE = date(2026, 12, 26)
OUTPUT_DIR = Path("data/raw")

COUNTRY_CURRENCY = {
    "ID": ("IDR", "Java", "Sumatra", "Bali"),
    "SG": ("SGD", "Central", "East", "West"),
    "MY": ("MYR", "Klang Valley", "Penang", "Johor"),
    "EU": ("EUR", "Western Europe", "Central Europe", "Nordics"),
    "US": ("USD", "West Coast", "East Coast"),
}
COUNTRY_WEIGHTS = ["ID", "ID", "ID", "SG", "SG", "MY", "MY", "EU", "US", "US"]

# Rough static rates ONLY to size realistic synthetic bills.
# Real FX reporting uses live Frankfurter v2 (BI/ECB) rates in the pipeline.
PLANS = {
    "Starter": Decimal("99.00"),
    "Growth": Decimal("299.00"),
    "Enterprise": Decimal("899.00"),
}
PLAN_ORDER = ["Starter", "Growth", "Enterprise"]
APPROX_PER_USD = {
    "USD": Decimal("1"),
    "IDR": Decimal("16000"),
    "SGD": Decimal("1.34"),
    "MYR": Decimal("4.45"),
    "EUR": Decimal("0.92"),
}


def fmt_money(amount: Decimal, currency: str) -> str:
    if currency == "IDR":
        return str(int(amount.quantize(Decimal("1"), rounding=ROUND_HALF_UP)))
    return str(amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def to_currency(usd_amount: Decimal, currency: str) -> Decimal:
    raw = usd_amount * APPROX_PER_USD[currency]
    if currency == "IDR":
        return (raw / Decimal("1000")).quantize(
            Decimal("1"), rounding=ROUND_HALF_UP
        ) * Decimal("1000")
    return raw.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def rand_date(rng: random.Random, start: date, end: date) -> date:
    return start + timedelta(days=rng.randint(0, (end - start).days))


def write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    rng = random.Random(SEED)
    Faker.seed(SEED)
    fake = Faker()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. customers.csv (600 rows)
    customers = []
    customer_meta = {}
    missing_region = 0
    bad_case = 0
    for i in range(1, 601):
        cid = f"CUST-{i:04d}"
        country = rng.choice(COUNTRY_WEIGHTS)
        currency, *regions = COUNTRY_CURRENCY[country]
        region = rng.choice(regions)
        segment = rng.choices(["SMB", "Mid-Market", "Enterprise"], weights=[55, 30, 15])[0]
        signup = rand_date(rng, date(2024, 9, 1), date(2026, 8, 31))

        raw_country = country
        if rng.random() < 0.04:
            region = ""
            missing_region += 1
        if rng.random() < 0.07:
            raw_country = country.lower() if rng.random() < 0.7 else country.capitalize()
            bad_case += 1

        customers.append({
            "customer_id": cid,
            "company_name": fake.company(),
            "country": raw_country,
            "region": region,
            "segment": segment,
            "billing_currency": currency,
            "signup_date": signup.isoformat(),
        })
        customer_meta[cid] = {"currency": currency, "signup": signup}

    # 2. subscriptions.csv (600 initial + 150 plan upgrades = 750 rows)
    subscriptions = []
    sub_by_customer = {}
    sub_counter = 1
    upgrade_ids = {c["customer_id"] for c in rng.sample(customers, 150)}

    for c in customers:
        cid = c["customer_id"]
        currency = c["billing_currency"]
        start = max(START_DATE, customer_meta[cid]["signup"])

        if cid in upgrade_ids:
            plan = rng.choices(PLAN_ORDER[:2], weights=[65, 35])[0]
            seats = rng.randint(2, 15) if plan == "Starter" else rng.randint(10, 40)
            max_up = min(END_DATE - timedelta(days=30), start + timedelta(days=360))
            upgrade_date = (
                rand_date(rng, start + timedelta(days=30), max_up)
                if max_up > start + timedelta(days=30)
                else min(END_DATE - timedelta(days=5), start + timedelta(days=30))
            )
            old_rec = {
                "subscription_id": f"SUB-{sub_counter:04d}",
                "customer_id": cid,
                "plan_name": plan,
                "billing_cycle": rng.choice(["monthly", "monthly", "annual"]),
                "seats": str(seats),
                "currency": currency,
                "base_price": fmt_money(to_currency(PLANS[plan], currency), currency),
                "effective_from": start.isoformat(),
                "effective_to": (upgrade_date - timedelta(days=1)).isoformat(),
                "status": "superseded",
            }
            sub_counter += 1

            new_plan = PLAN_ORDER[PLAN_ORDER.index(plan) + 1]
            new_rec = {
                "subscription_id": f"SUB-{sub_counter:04d}",
                "customer_id": cid,
                "plan_name": new_plan,
                "billing_cycle": old_rec["billing_cycle"],
                "seats": str(seats + rng.randint(5, 25)),
                "currency": currency,
                "base_price": fmt_money(to_currency(PLANS[new_plan], currency), currency),
                "effective_from": upgrade_date.isoformat(),
                "effective_to": "",
                "status": rng.choices(["active", "churned"], weights=[88, 12])[0],
            }
            sub_counter += 1
            subscriptions.extend([old_rec, new_rec])
            sub_by_customer[cid] = [old_rec, new_rec]
        else:
            plan = rng.choices(PLAN_ORDER, weights=[50, 35, 15])[0]
            seats = (
                rng.randint(2, 15) if plan == "Starter"
                else (rng.randint(10, 40) if plan == "Growth" else rng.randint(35, 120))
            )
            rec = {
                "subscription_id": f"SUB-{sub_counter:04d}",
                "customer_id": cid,
                "plan_name": plan,
                "billing_cycle": rng.choice(["monthly", "monthly", "annual"]),
                "seats": str(seats),
                "currency": currency,
                "base_price": fmt_money(to_currency(PLANS[plan], currency), currency),
                "effective_from": start.isoformat(),
                "effective_to": "",
                "status": rng.choices(["active", "churned"], weights=[85, 15])[0],
            }
            sub_counter += 1
            subscriptions.append(rec)
            sub_by_customer[cid] = [rec]

    # 3. invoices.csv, invoice_lines.csv, payments.csv
    invoices = []
    invoice_lines = []
    payments = []
    line_counter = 1
    pay_counter = 1
    weekend_invoices = 0
    mismatch_invoices = 0
    dup_webhooks = 0
    late_payments = 0
    refunds = 0

    for inv_idx in range(1, 9001):
        iid = f"INV-{inv_idx:05d}"
        c = rng.choice(customers)
        cid = c["customer_id"]
        currency = c["billing_currency"]
        start = max(START_DATE, customer_meta[cid]["signup"])
        issue = rand_date(rng, start, END_DATE)
        if issue.weekday() >= 5:
            weekend_invoices += 1

        chosen_sub = sub_by_customer[cid][0]
        for s in sub_by_customer[cid]:
            eff_from = date.fromisoformat(s["effective_from"])
            eff_to = date.fromisoformat(s["effective_to"]) if s["effective_to"] else END_DATE
            if eff_from <= issue <= eff_to:
                chosen_sub = s
                break

        base_amt = Decimal(chosen_sub["base_price"])
        due = issue + timedelta(days=rng.choice([7, 14, 30]))

        lines_for_inv = [("base_fee", f"{chosen_sub['plan_name']} plan base", 1, base_amt)]
        if rng.random() < 0.55:
            lines_for_inv.append(
                ("extra_seats", "Additional user seats", rng.randint(1, 8), to_currency(Decimal("12.00"), currency))
            )
        if rng.random() < 0.23:
            lines_for_inv.append(
                ("overage", "API / usage overage block", rng.randint(1, 5), to_currency(Decimal("18.00"), currency))
            )

        inv_total = Decimal("0")
        for ltype, desc, qty, unit_price in lines_for_inv:
            line_amt = unit_price * qty
            inv_total += line_amt
            invoice_lines.append({
                "line_id": f"LIN-{line_counter:06d}",
                "invoice_id": iid,
                "line_type": ltype,
                "description": desc,
                "quantity": str(qty),
                "unit_price": fmt_money(unit_price, currency),
                "line_amount": fmt_money(line_amt, currency),
            })
            line_counter += 1

        reported_total = inv_total
        if rng.random() < 0.0017:
            reported_total = inv_total + to_currency(Decimal("5.00"), currency)
            mismatch_invoices += 1

        status = rng.choices(["paid", "open", "void"], weights=[88, 9, 3])[0]
        invoices.append({
            "invoice_id": iid,
            "customer_id": cid,
            "subscription_id": chosen_sub["subscription_id"],
            "issue_date": issue.isoformat(),
            "due_date": due.isoformat(),
            "currency": currency,
            "total_amount": fmt_money(reported_total, currency),
            "status": status,
        })

        if status == "paid":
            paid_at = min(END_DATE, issue + timedelta(days=rng.randint(0, 10)))
            lag_days = 0
            if rng.random() < 0.06:
                cand_lag = rng.choice([2, 3])
                if paid_at + timedelta(days=cand_lag) <= END_DATE:
                    lag_days = cand_lag
                    late_payments += 1
            synced_at = paid_at + timedelta(days=lag_days)
            method = rng.choice(["bank_transfer", "card", "virtual_account", "ewallet"])

            pay_rec = {
                "payment_id": f"PAY-{pay_counter:05d}",
                "invoice_id": iid,
                "paid_at": paid_at.isoformat(),
                "synced_at": synced_at.isoformat(),
                "currency": currency,
                "amount": fmt_money(reported_total, currency),
                "payment_type": "charge",
                "payment_method": method,
            }
            pay_counter += 1
            payments.append(pay_rec)

            if rng.random() < 0.04:
                payments.append(dict(pay_rec))
                dup_webhooks += 1

            if rng.random() < 0.025:
                refund_pct = Decimal(str(rng.choice([0.15, 0.25, 0.50])))
                refund_date = min(END_DATE, paid_at + timedelta(days=rng.randint(1, 14)))
                payments.append({
                    "payment_id": f"PAY-{pay_counter:05d}",
                    "invoice_id": iid,
                    "paid_at": refund_date.isoformat(),
                    "synced_at": refund_date.isoformat(),
                    "currency": currency,
                    "amount": fmt_money(-(reported_total * refund_pct), currency),
                    "payment_type": "refund",
                    "payment_method": method,
                })
                pay_counter += 1
                refunds += 1

    # 4. vendor_bills.csv (1,800 rows)
    vendors = [
        ("AWS Cloud", "cloud_infra", "USD"),
        ("Snowflake", "data_platform", "USD"),
        ("GitHub Enterprise", "saas_tools", "USD"),
        ("Datadog", "observability", "USD"),
        ("Google Workspace", "saas_tools", "USD"),
        ("Jakarta Payroll Co", "payroll", "IDR"),
        ("Singapore Ops Agency", "marketing", "SGD"),
        ("KL Performance Ads", "marketing", "MYR"),
        ("EU Legal Counsel", "legal", "EUR"),
    ]
    vendor_weights = [26, 12, 10, 8, 10, 16, 8, 5, 5]
    vendor_bills = []
    for i in range(1, 1801):
        vname, cat, vcurr = rng.choices(vendors, weights=vendor_weights)[0]
        bill_date = rand_date(rng, START_DATE, END_DATE)
        if cat == "payroll":
            usd_val = Decimal(rng.randint(4500, 12000))
        elif cat == "cloud_infra":
            usd_val = Decimal(rng.randint(600, 4200))
        elif cat == "marketing":
            usd_val = Decimal(rng.randint(400, 3000))
        else:
            usd_val = Decimal(rng.randint(150, 1800))
        vendor_bills.append({
            "bill_id": f"BILL-{i:05d}",
            "vendor_name": vname,
            "category": cat,
            "bill_date": bill_date.isoformat(),
            "currency": vcurr,
            "amount": fmt_money(to_currency(usd_val, vcurr), vcurr),
            "status": rng.choices(["paid", "pending"], weights=[92, 8])[0],
        })

    write_csv(
        OUTPUT_DIR / "customers.csv",
        ["customer_id", "company_name", "country", "region", "segment", "billing_currency", "signup_date"],
        customers,
    )
    write_csv(
        OUTPUT_DIR / "subscriptions.csv",
        ["subscription_id", "customer_id", "plan_name", "billing_cycle", "seats", "currency", "base_price", "effective_from", "effective_to", "status"],
        subscriptions,
    )
    write_csv(
        OUTPUT_DIR / "invoices.csv",
        ["invoice_id", "customer_id", "subscription_id", "issue_date", "due_date", "currency", "total_amount", "status"],
        invoices,
    )
    write_csv(
        OUTPUT_DIR / "invoice_lines.csv",
        ["line_id", "invoice_id", "line_type", "description", "quantity", "unit_price", "line_amount"],
        invoice_lines,
    )
    write_csv(
        OUTPUT_DIR / "payments.csv",
        ["payment_id", "invoice_id", "paid_at", "synced_at", "currency", "amount", "payment_type", "payment_method"],
        payments,
    )
    write_csv(
        OUTPUT_DIR / "vendor_bills.csv",
        ["bill_id", "vendor_name", "category", "bill_date", "currency", "amount", "status"],
        vendor_bills,
    )

    total = len(customers) + len(subscriptions) + len(invoices) + len(invoice_lines) + len(payments) + len(vendor_bills)
    print(f"Generated {total:,} total rows in {OUTPUT_DIR}/")
    print(f"  customers.csv:     {len(customers):,} (missing region: {missing_region}, mixed-case country: {bad_case})")
    print(f"  subscriptions.csv: {len(subscriptions):,} (upgraded customers: {len(upgrade_ids)})")
    print(f"  invoices.csv:      {len(invoices):,} (weekend dates: {weekend_invoices}, line-sum mismatches: {mismatch_invoices})")
    print(f"  invoice_lines.csv: {len(invoice_lines):,}")
    print(f"  payments.csv:      {len(payments):,} (duplicate webhooks: {dup_webhooks}, late syncs: {late_payments}, refunds: {refunds})")
    print(f"  vendor_bills.csv:  {len(vendor_bills):,}")


if __name__ == "__main__":
    main()
