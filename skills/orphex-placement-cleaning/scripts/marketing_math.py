#!/usr/bin/env python3
"""Deterministic, offline marketing arithmetic. JSON stdin -> JSON stdout.

Optional Python 3 helper; it does not fetch data or mutate advertising accounts.
Only read-csv opens a file: the one local export its request names, for reading.
All money inputs are decimal major units with a supplied currency. Reports expose
assumptions; statistical approximations are diagnostics, not causal proof.
"""
import csv
import io
import json
import math
import re
import sys
import unicodedata
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, ROUND_FLOOR
from statistics import NormalDist


class InputError(ValueError):
    pass


def number(value, name, *, nonnegative=True):
    if value is None or isinstance(value, bool) or value == "":
        raise InputError(name + " is missing or not a number")
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise InputError(name + " must be numeric") from None
    if not result.is_finite() or not math.isfinite(float(result)) or (nonnegative and result < 0):
        raise InputError(name + " must be finite" + (" and nonnegative" if nonnegative else ""))
    return result


TWO_DECIMAL_CURRENCIES = {"USD", "EUR", "GBP", "TRY", "CAD", "AUD", "NZD", "SGD", "CHF"}


def money(value, name, currency=None):
    if currency not in TWO_DECIMAL_CURRENCIES:
        raise InputError("minor-unit allocation supports only " + ", ".join(sorted(TWO_DECIMAL_CURRENCIES)) + "; normalize or use a reviewed currency-aware calculator for other currencies")
    result = number(value, name)
    if result.quantize(Decimal("0.01")) != result:
        raise InputError(name + " must have at most two decimal places; minor-unit currencies require normalization")
    return int(result * 100)


def single_currency(rows, supplied=None):
    currencies = {row.get("currency") for row in rows}
    if supplied:
        currencies.add(supplied)
    if None in currencies or "" in currencies or len(currencies) != 1:
        raise InputError("one explicit currency is required; mixed currencies cannot be added without supplied FX normalization")
    currency = next(iter(currencies))
    if not isinstance(currency, str) or len(currency) != 3 or not currency.isalpha() or currency != currency.upper():
        raise InputError("currency must be an uppercase three-letter code")
    return currency


def rows_of(data, key):
    rows = data.get(key)
    if not isinstance(rows, list) or not rows or any(not isinstance(row, dict) for row in rows):
        raise InputError(key + ' must be a non-empty array of objects')
    return rows


def weighted_ratio(data):
    rows = rows_of(data, "rows")
    if not isinstance(rows, list) or not rows:
        raise InputError("rows must be a non-empty array")
    numerator_key = data.get("numerator", "numerator")
    denominator_key = data.get("denominator", "denominator")
    if not isinstance(numerator_key, str) or not isinstance(denominator_key, str):
        raise InputError("numerator and denominator must name columns")
    numerator = sum((number(row.get(numerator_key), numerator_key) for row in rows), Decimal(0))
    denominator = sum((number(row.get(denominator_key), denominator_key) for row in rows), Decimal(0))
    currency = single_currency(rows) if data.get("money") is True else None
    scale = number(data.get("scale", 1), "scale")
    return {"numerator": float(numerator), "denominator": float(denominator), "value": float(numerator / denominator * scale) if denominator else None,
            "status": "defined" if denominator else "undefined-zero-denominator", "currency": currency, "rows": len(rows)}


def reallocate(data):
    rows = rows_of(data, "budgets")
    if not isinstance(rows, list) or not rows:
        raise InputError("budgets must be a non-empty array of unique budget entities")
    currency = single_currency(rows)
    ids = [row.get("id") for row in rows]
    if any(not isinstance(item, str) or not item for item in ids) or len(set(ids)) != len(ids):
        raise InputError("budget IDs must be unique: a shared budget is one entity")
    total = money(data.get("total"), "total", currency)
    prepared = []
    for row in rows:
        minimum = money(row.get("minimum"), row["id"] + ".minimum", currency)
        maximum = money(row.get("maximum"), row["id"] + ".maximum", currency)
        current = money(row.get("current"), row["id"] + ".current", currency)
        weight = number(row.get("weight"), row["id"] + ".weight")
        if not isinstance(row.get("frozen", False), bool):
            raise InputError("frozen must be boolean")
        if minimum > maximum or not minimum <= current <= maximum:
            raise InputError("current budget must be within supplied minimum/maximum bounds")
        if row.get("frozen", False):
            minimum = maximum = current
        prepared.append({"id": row["id"], "minimum": minimum, "maximum": maximum, "current": current, "weight": weight})
    if sum(row["current"] for row in prepared) != total:
        raise InputError("fixed total must equal the sum of current unique budget entities; a total change needs a separate authorized proposal")
    if sum(row["minimum"] for row in prepared) > total or sum(row["maximum"] for row in prepared) < total:
        raise InputError("fixed total is infeasible under supplied bounds")
    # Allocate residual above floors proportionally to supplied weights, capping
    # saturated entities and repeating. Weights express a user's scenario, not
    # learned marginal returns. Zero-weight entities receive no residual.
    amounts = [Decimal(row["minimum"]) for row in prepared]
    residual = Decimal(total) - sum(amounts)
    active = {i for i, row in enumerate(prepared) if row["weight"] > 0 and row["maximum"] > row["minimum"]}
    while residual > 0:
        if not active:
            raise InputError("positive residual cannot be assigned using supplied positive weights and bounds")
        weight_sum = sum(prepared[i]["weight"] for i in active)
        shares = {i: residual * prepared[i]["weight"] / weight_sum for i in active}
        capped = [i for i in active if shares[i] >= Decimal(prepared[i]["maximum"]) - amounts[i]]
        if not capped:
            for i, share in shares.items():
                amounts[i] += share
            residual = Decimal(0)
        else:
            for i in capped:
                capacity = Decimal(prepared[i]["maximum"]) - amounts[i]
                amounts[i] += capacity
                residual -= capacity
                active.remove(i)
    cents = [int(amount.to_integral_value(rounding=ROUND_FLOOR)) for amount in amounts]
    remainder = total - sum(cents)
    order = sorted(range(len(prepared)), key=lambda i: (-(amounts[i] - cents[i]), prepared[i]["id"]))
    for i in order:
        if remainder and cents[i] < prepared[i]["maximum"]:
            cents[i] += 1
            remainder -= 1
    if remainder or sum(cents) != total:
        raise InputError("minor-unit reconciliation failed")
    return {"currency": currency, "total": total / 100, "allocation": [{"id": row["id"], "current": row["current"] / 100,
            "proposed": cents[i] / 100, "delta": (cents[i] - row["current"]) / 100} for i, row in enumerate(prepared)],
            "method": "supplied-weight scenario above floors with caps and deterministic largest-remainder cents; no marginal-return forecast"}


WEEKDAY_NAMES = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def iso_day(value, name):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise InputError(name + " must be a YYYY-MM-DD date") from None


def dated_spend(data, currency):
    """Split dated spend rows at the last complete day and count the period in days or supplied weights."""
    if any(data.get(name) not in (None, "") for name in ("spent", "elapsed_days", "period_days", "spent_today")):
        raise InputError("daily_spend replaces spent, elapsed_days, period_days and spent_today; send one form")
    start, end = iso_day(data.get("period_start"), "period_start"), iso_day(data.get("period_end"), "period_end")
    if data.get("last_complete_day") in (None, ""):
        raise InputError("last_complete_day is unknown: it follows from the account time zone and the time the export was pulled; a partial day is not guessed")
    cutoff = iso_day(data.get("last_complete_day"), "last_complete_day")
    if not start <= min(cutoff, end):
        raise InputError("require period_start <= period_end and at least one complete day in the period")
    supplied = data.get("day_weights") or {}
    if not isinstance(supplied, dict):
        raise InputError("day_weights must map weekday names or dates to weights")
    weights = {key if key in WEEKDAY_NAMES else iso_day(key, "day_weights key " + repr(key) + " is not a lowercase English weekday, so it"): number(value, "day_weights " + key) for key, value in supplied.items()}
    # A dated weight beats its weekday; an unnamed day counts as 1.
    days = {day: weights.get(day, weights.get(WEEKDAY_NAMES[day.weekday()], Decimal(1))) for day in (start + timedelta(days=offset) for offset in range((end - start).days + 1))}
    if not sum(days.values()):
        raise InputError("at least one day of the period needs a positive weight")
    rows = rows_of(data, "daily_spend")
    single_currency(rows, currency)
    if len({row.get("budget_id") for row in rows}) > 1:
        raise InputError("daily_spend names more than one budget_id; send one request per budget")
    by_day, outside = {}, []
    for row in rows:
        day = iso_day(row.get("date"), "daily_spend date")
        amount = money(row.get("spend"), "spend on " + day.isoformat(), currency)
        if day in days:
            by_day[day] = by_day.get(day, 0) + amount
        else:
            outside.append(amount)
    today = cutoff + timedelta(days=1)
    late = [day.isoformat() for day in sorted(by_day) if day > today]
    if late:
        raise InputError("spend is dated after the partial day " + today.isoformat() + ": " + ", ".join(late) + "; check last_complete_day")
    missing = [day.isoformat() for day, weight in days.items() if day <= cutoff and weight and day not in by_day]
    if missing:
        raise InputError("no spend row for " + ", ".join(missing) + "; a missing day is unknown, not zero, so add a row with spend 0 only when the user confirms it")
    return {"spent": sum(amount for day, amount in by_day.items() if day <= cutoff), "today": by_day.get(today),
            "elapsed": sum(weight for day, weight in days.items() if day <= cutoff), "total_days": sum(days.values()),
            "period": {"start": start.isoformat(), "end": end.isoformat(), "last_complete_day": min(cutoff, end).isoformat(),
                       "outside_rows": len(outside), "outside_spend": sum(outside) / 100}}


def pacing(data):
    currency = single_currency([{"currency": data.get("currency")}])
    budget = money(data.get("period_budget"), "period_budget", currency)
    if "daily_spend" in data:
        dated = dated_spend(data, currency)
        spent, today, elapsed, total_days = (dated[name] for name in ("spent", "today", "elapsed", "total_days"))
    else:
        dated = {"period": None}
        spent = money(data.get("spent"), "spent", currency)
        today = money(data.get("spent_today"), "spent_today", currency) if data.get("spent_today") not in (None, "") else None
        elapsed = number(data.get("elapsed_days"), "elapsed_days")
        total_days = number(data.get("period_days"), "period_days")
        if total_days <= 0 or elapsed <= 0 or elapsed > total_days:
            raise InputError("require 0 < elapsed_days <= period_days")
    remaining = total_days - elapsed
    # Today's partial spend moves the live balance and the overspend, never the full-day plan.
    over = max(spent + (today or 0) - budget, 0)
    # An exhausted balance needs 0 per day; an overspent one has no daily target.
    has_target = remaining and not over
    has_lower = data.get("future_daily_min") not in (None, "")
    has_upper = data.get("future_daily_max") not in (None, "")
    if has_lower != has_upper:
        raise InputError("future daily scenario bounds must be supplied together")
    lower = number(data.get("future_daily_min"), "future_daily_min") if has_lower else None
    upper = number(data.get("future_daily_max"), "future_daily_max") if has_upper else None
    if has_lower and lower > upper:
        raise InputError("future daily lower bound cannot exceed upper bound")
    round_money = lambda value: float((value / 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    return {"currency": currency, "spent": spent / 100, "period_budget": budget / 100, "remaining_budget": (budget - spent) / 100,
            "elapsed_days": float(elapsed), "period_days": float(total_days), "period": dated["period"],
            "planned_to_date": round_money(Decimal(budget) * elapsed / total_days),
            "spent_today": None if today is None else today / 100, "current_balance": None if today is None else (budget - spent - today) / 100,
            "linear_projection": round_money(Decimal(spent) / elapsed * total_days) if elapsed else None,
            "scenario_min": round_money(Decimal(spent) + lower * 100 * remaining) if has_lower else None,
            "scenario_max": round_money(Decimal(spent) + upper * 100 * remaining) if has_upper else None,
            "over_budget": over / 100,
            "required_future_daily": round_money(Decimal(budget - spent) / remaining) if has_target else None,
            "scenario_status": "supplied-bounds" if has_lower else "unavailable-no-future-bounds",
            "assumption": "supplied future daily bounds; linear scenario is not a spend guarantee; actual spend can exceed remaining budget"}


LEDGER = ["gross_revenue", "discounts", "refunds", "cost_of_goods", "fulfilment", "payment_fees", "ad_spend"]


def ledger_line(amounts):
    """Contribution arithmetic for one product or total; an unknown amount (None) empties what needs it."""
    def less(start, *names):
        return None if start is None or any(amounts[name] is None for name in names) else start - sum(amounts[name] for name in names)

    def ratio(top, bottom):
        return float(top / bottom) if top is not None and bottom else None

    gross, ads = amounts["gross_revenue"], amounts["ad_spend"]
    net = less(gross, "discounts", "refunds")
    before = less(net, "cost_of_goods", "fulfilment", "payment_fees")
    after = less(before, "ad_spend")
    shown = {"gross_revenue": gross, "net_revenue": net, "ad_spend": ads, "contribution_before_ads": before, "contribution_after_ads": after}
    return {**{name: None if value is None else float(value) for name, value in shown.items()},
            "contribution_margin": ratio(after, net), "gross_roas": ratio(gross, ads), "net_roas": ratio(net, ads),
            "break_even_net_roas": ratio(net, before) if before is not None and before > 0 else None}


def check_source(source, sums):
    """Compare supplied source totals with the products; the difference stays one line, never spread."""
    checks = {}
    for name, total in source.items():
        gap = None if sums[name] is None else total - sums[name]
        status = "unknown-product-amount-missing" if gap is None else "products-exceed-source" if gap < 0 else "unallocated" if gap else "matches"
        checks[name] = {"source_total": float(total), "products_total": None if gap is None else float(sums[name]), "unallocated": None if gap is None else float(gap), "status": status}
    return checks


def profitability(data):
    rows = rows_of(data, "products")
    if not isinstance(rows, list) or not rows:
        raise InputError("products must be a non-empty array")
    currency = single_currency(rows)
    ids = [row.get("id") or row.get("product_id") for row in rows]
    if len(set(ids)) != len(ids) or any(not item for item in ids):
        raise InputError("product IDs must be unique")
    supplied = data.get("source_totals") or {}
    if not isinstance(supplied, dict) or any(name not in LEDGER for name in supplied):
        raise InputError("source_totals must map these fields to amounts: " + ", ".join(LEDGER))
    source = {name: number(value, "source_totals." + name) for name, value in supplied.items()}
    results, missing, sums = [], [], dict.fromkeys(LEDGER, Decimal(0))
    for item, row in zip(ids, rows):
        values = {key: None if row.get(key) in (None, "") else number(row[key], key) for key in LEDGER}
        line = ledger_line(values)
        if line["net_revenue"] is not None and line["net_revenue"] < 0:
            raise InputError("discounts and refunds cannot exceed gross revenue in this simple same-period ledger")
        unknown = [key for key in LEDGER if values[key] is None]
        if unknown:
            missing.append({"id": item, "fields": unknown})
        sums = {key: None if None in (sums[key], values[key]) else sums[key] + values[key] for key in LEDGER}
        results.append({"id": item, **line, "observed_roas": line["net_roas"]})
    totals, checks = ledger_line(sums), check_source(source, sums)
    settled = checks and all(check["status"] in ("matches", "unallocated") for check in checks.values())
    return {"currency": currency, "products": results, "missing_amounts": missing, "totals": totals, "total_contribution_after_ads": totals["contribution_after_ads"],
            "source_check": checks, "totals_with_unallocated": ledger_line({**sums, **source}) if settled else None,
            "scope": "supplied same-period costs and revenue; tax, overhead, returns lag and customer lifetime value are not inferred"}


def cohort(data):
    rows = rows_of(data, "cohorts")
    if not isinstance(rows, list) or not rows:
        raise InputError("cohorts must be a non-empty array")
    currency = single_currency(rows)
    horizon = number(data.get("common_observed_days"), "common_observed_days")
    if horizon <= 0:
        raise InputError("common observed horizon must be positive")
    output = []
    for row in rows:
        customers = number(row.get("customers"), "customers")
        age = number(row.get("observed_days"), "observed_days")
        if customers <= 0 or customers != customers.to_integral_value() or age < horizon:
            raise InputError("customer counts must be positive integers and every cohort must have matured through the common horizon")
        revenue = number(row.get("revenue_at_common_horizon"), "revenue_at_common_horizon")
        acquisition = number(row.get("acquisition_cost"), "acquisition_cost")
        output.append({"id": row.get("id"), "customers": int(customers), "observed_revenue_per_customer": float(revenue / customers),
                       "acquisition_cost_per_customer": float(acquisition / customers), "observed_days": float(horizon)})
    return {"currency": currency, "cohorts": output, "scope": "observed revenue at the supplied common horizon; not profit and not a lifetime-value forecast"}


def experiment(data):
    mode = data.get("mode", "review")
    alpha = float(number(data.get("alpha", 0.05), "alpha"))
    if not 1e-12 <= alpha <= 1 - 1e-12:
        raise InputError("alpha must be within supported numerical range [1e-12, 1-1e-12]")
    z = NormalDist().inv_cdf(1 - alpha / 2)
    if mode == "plan":
        p1 = float(number(data.get("baseline_rate"), "baseline_rate"))
        p2 = float(number(data.get("target_rate"), "target_rate"))
        power = float(number(data.get("power", 0.8), "power"))
        if not 0 < p1 < 1 or not 0 < p2 < 1 or p1 == p2 or not 1e-12 <= power <= 1 - 1e-12:
            raise InputError("plan requires distinct rates strictly between zero and one and power between zero and one")
        pooled = (p1 + p2) / 2
        size = math.ceil((z * math.sqrt(2 * pooled * (1 - pooled)) + NormalDist().inv_cdf(power) * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2 / (p2 - p1) ** 2)
        return {"approximate_per_arm": size, "approximate_total": size * 2, "relative_effect": (p2 - p1) / p1,
                "absolute_effect": p2 - p1, "method": "equal-arm, independent binary-outcome two-sided normal approximation; fixed horizon, no clustering, sequential peeking or multiplicity correction"}
    if mode != "review":
        raise InputError("experiment mode must be plan or review")
    counts = {}
    for arm in ["control", "treatment"]:
        n = number(data.get(arm + "_trials"), arm + "_trials")
        k = number(data.get(arm + "_successes"), arm + "_successes")
        if n <= 0 or k > n or n != n.to_integral_value() or k != k.to_integral_value():
            raise InputError("independent binary outcomes require integer successes within positive integer trial counts")
        counts[arm] = (int(k), int(n))
    c, nc = counts["control"]
    t, nt = counts["treatment"]
    pc, pt = c / nc, t / nt
    # A normal difference interval is intentionally withheld for sparse tails.
    enough = min(c, nc - c, t, nt - t) >= 10
    if not enough:
        return {"control_rate": pc, "treatment_rate": pt, "difference": pt - pc, "ci_low": None, "ci_high": None,
                "status": "unsupported-sparse-normal-approximation", "method": "use an appropriate exact or score method; no automatic winner"}
    half = z * math.sqrt(pc * (1 - pc) / nc + pt * (1 - pt) / nt)
    lower, upper = pt - pc - half, pt - pc + half
    return {"control_rate": pc, "treatment_rate": pt, "difference": pt - pc, "ci_low": lower, "ci_high": upper,
            "status": "direction-supported-by-interval" if lower > 0 or upper < 0 else "inconclusive",
            "method": "independent binary outcomes, unpooled two-sided normal difference interval; requires valid randomization, fixed horizon and separate business guardrails"}


# Field -> kind and the headings read-csv accepts besides the exact template name.
# Google publishes most of them in English and Turkish: support.google.com
# google-ads/answer 11305867, 2454071, 2454072, 2472708, 6270625 and 10702623,
# analytics/answer 9143382 and merchants/answer 7052112. The rest are the template
# names in words and plain translations. A heading with a second meaning stays out:
# Analytics "Refunds" is a count, "Maliyet" in a product file may be goods or ads, and
# "Budget" in an ads report is a daily average.
READ_COLUMNS = {
    "date": ("date", ["Day", "Date", "Gün", "Tarih"]),
    "budget_id": ("id", []),
    "campaign_id": ("id", ["Campaign ID", "Kampanya kimliği"]),
    "ad_group_id": ("id", ["Ad group ID", "Reklam grubu kimliği"]),
    "id": ("id", ["ID", "Kimlik"]),
    "campaign": ("id", ["Campaign", "Campaign name", "Kampanya", "Kampanya adı"]),
    "ad_group": ("id", ["Ad group", "Ad group name", "Reklam grubu", "Reklam grubu adı"]),
    "query": ("id", ["Search term", "Arama terimi"]),
    "product_id": ("id", ["Item ID", "Öğe kimliği", "SKU", "Product ID", "Ürün kimliği", "Stok kodu"]),
    "matched_keyword": ("text", ["Keyword", "Anahtar kelime"]),
    "match_type": ("text", ["Match type", "Eşleme türü"]),
    "currency": ("currency", ["Currency", "Currency code", "Para birimi", "Para birimi kodu"]),
    "impressions": ("count", ["Impressions", "Impr.", "Gösterimler", "Göst.", "Göstr."]),
    "clicks": ("count", ["Clicks", "Tıklamalar", "Tıklama sayısı"]),
    "conversions": ("count", ["Conversions", "Dönüşümler"]),
    "conversion_value": ("money", ["Conversion value", "Dönüşüm değeri"]),
    "spend": ("money", ["Cost", "Spend", "Google Ads cost", "Maliyet", "Harcama", "Google Ads maliyeti"]),
    "gross_revenue": ("money", ["Gross item revenue", "Gross revenue", "Brüt öğe geliri", "Brüt gelir", "Brüt satış"]),
    "discounts": ("money", ["Item discount amount", "Discount amount", "Öğe indirim tutarı", "İndirim tutarı"]),
    "refunds": ("money", ["Item refund amount", "Refund amount", "Öğe geri ödeme tutarı", "Geri ödeme tutarı", "İade tutarı"]),
    "cost_of_goods": ("money", ["Cost of goods sold", "Satılan malların maliyeti"]),
    "fulfilment": ("money", ["Fulfilment cost", "Fulfillment cost", "Lojistik maliyeti"]),
    "payment_fees": ("money", ["Payment fees", "Ödeme ücretleri"]),
    "ad_spend": ("money", ["Ad spend", "Google Ads cost", "Reklam harcaması", "Google Ads maliyeti"]),
    "period_budget": ("money", ["Period budget", "Dönem bütçesi"]),
    "start_date": ("date", ["Start date", "Başlangıç tarihi"]),
    "end_date": ("date", ["End date", "Bitiş tarihi"]),
    "cohort": ("text", ["Cohort"]),
    "stage": ("text", ["Stage", "Aşama"]),
    "platform_leads": ("count", ["Platform leads"]),
    "leads": ("count", ["Leads", "Lead sayısı"]),
    "matched_leads": ("count", ["Matched leads", "Eşleşen lead sayısı"]),
    "qualified_leads": ("count", ["Qualified leads", "Nitelikli lead sayısı"]),
    "won_customers": ("count", ["Won customers", "Kazanılan müşteri sayısı"]),
    "won_revenue": ("money", ["Won revenue", "Kazanılan gelir"]),
    "value": ("money", ["Value", "Değer"]),
    "observed_days": ("count", ["Observed days"]),
}
# "key" fields say what a row is about; "expected" fields are reported when absent.
# A header needs an amount too: money, or also a count where "amounts" says so.
READ_JOBS = {
    "daily-spend": {"key": ["date", "budget_id", "campaign_id", "id", "campaign"], "expected": ["date", "spend"],
                    "fields": ["date", "budget_id", "campaign_id", "id", "campaign", "currency", "spend"]},
    "search-terms": {"key": ["query"], "expected": ["query", "campaign_id", "ad_group_id", "spend", "clicks", "conversions"],
                     "fields": ["query", "campaign_id", "ad_group_id", "campaign", "ad_group", "matched_keyword", "match_type", "currency",
                                "impressions", "clicks", "spend", "conversions", "conversion_value"]},
    "products": {"key": ["product_id"], "expected": ["product_id", "gross_revenue", "discounts", "refunds", "cost_of_goods", "fulfilment", "payment_fees", "ad_spend"],
                 "fields": ["product_id", "currency", "gross_revenue", "discounts", "refunds", "cost_of_goods", "fulfilment", "payment_fees", "ad_spend"]},
    "budgets": {"key": ["budget_id", "campaign_id", "id", "campaign"], "expected": ["period_budget"],
                "fields": ["budget_id", "campaign_id", "id", "campaign", "currency", "period_budget", "start_date", "end_date"]},
    "leads": {"key": ["campaign_id", "campaign"], "expected": ["campaign_id"], "amounts": ("money", "count"),
              "fields": ["cohort", "campaign_id", "campaign", "stage", "currency", "spend", "platform_leads", "leads", "matched_leads", "qualified_leads",
                         "won_customers", "won_revenue", "value", "observed_days"]},
}
NO_VALUE = {"", "-", "--", "–", "—"}
CURRENCY_SIGNS = {"TL": "TRY", "₺": "TRY", "€": "EUR", "£": "GBP"}
NOT_A_DOLLAR = {"TRY", "EUR", "GBP", "CHF"}
AMOUNT = re.compile(r"([^0-9.,+\-\s]*)\s*([0-9.,]+)\s*([^0-9.,+\-\s]*)")
TOTAL_LABEL = re.compile(r"((grand|general|genel|sub|ara)[ -]?)?(totals?|toplam)( ?:.*)?")
# English and Turkish names after fold(), in full and as their first three letters.
MONTHS = {form: number for number, names in enumerate([
    "january ocak", "february subat", "march mart", "april nisan", "may mayis", "june haziran", "july temmuz", "august agustos",
    "september eylul", "october ekim", "november kasim", "december aralik"], 1) for name in names.split() for form in (name, name[:3])}
WEEKDAYS = {"pzt", "cmt"} | {form for name in ("monday tuesday wednesday thursday friday saturday sunday "
    "pazartesi sali carsamba persembe cuma cumartesi pazar").split() for form in (name, name[:3])}


def fold(text):
    """Letter case, accents, dotted/dotless i, underscores and spacing do not change a heading."""
    plain = unicodedata.normalize("NFKD", text.replace("ı", "i"))
    return " ".join("".join(char for char in plain if not unicodedata.combining(char)).casefold().replace("_", " ").split())


def option(data, name, allowed):
    value = data.get(name)
    if value is not None and value not in allowed:
        raise InputError(name + " must be one of " + ", ".join(allowed))
    return value


def currency_marker(token, known=TWO_DECIMAL_CURRENCIES):
    """The ISO code a unit names, "$" for an unnamed dollar, or None for any other unit."""
    token = CURRENCY_SIGNS.get(token.upper(), token.upper())
    return token if token == "$" or token in known else None


def heading_unit(heading):
    """Split "Cost (USD)" into its name and currency; an unknown unit stays in the name."""
    match = re.fullmatch(r"(.+?)\s*\(([^()]+)\)", heading)
    marker = currency_marker(match[2]) if match else None
    return (match[1], marker) if marker else (heading, None)


def number_readings(digits):
    """Every valid reading of a number, by decimal mark; 1.234 has two different ones."""
    readings = {}
    for mark, decimal, group in [("comma", ",", "."), ("point", ".", ",")]:
        if re.fullmatch(r"([0-9]+|[1-9][0-9]{0,2}(\%s[0-9]{3})+)(\%s[0-9]+)?" % (group, decimal), digits):
            readings[mark] = Decimal(digits.replace(group, "").replace(decimal, "."))
    return readings


def date_readings(text):
    """Every valid reading of a calendar date, by day/month order; 03/04/2026 has two."""
    iso = re.fullmatch(r"([0-9]{4})-([0-9]{1,2})-([0-9]{1,2})", text)
    numeric = re.fullmatch(r"([0-9]{1,2})([./-])([0-9]{1,2})\2([0-9]{4})", text)
    words = [word for word in re.split(r"[ .,]+", fold(text)) if word and word not in WEEKDAYS]
    if iso:
        orders = {"day-first": (iso[1], iso[2], iso[3])}
        orders["month-first"] = orders["day-first"]
    elif numeric:
        orders = {"day-first": (numeric[4], numeric[3], numeric[1]), "month-first": (numeric[4], numeric[1], numeric[3])}
    elif len(words) == 3 and re.fullmatch(r"[a-z]+ [0-9]{1,2} [0-9]{4}|[0-9]{1,2} [a-z]+ [0-9]{4}", " ".join(words)):
        name, day = sorted(words[:2], key=str.isdigit)
        orders = {"day-first": (words[2], MONTHS.get(name, 0), day)}
        orders["month-first"] = orders["day-first"]
    else:
        orders = {}
    readings = {}
    for order, parts in orders.items():
        try:
            readings[order] = date(*map(int, parts))
        except ValueError:
            pass
    return readings


def settle(cells, supplied):
    """The supplied format, or the only one this file's unambiguous cells use; never a default."""
    if supplied:
        return supplied, "supplied"
    used = {next(iter(readings)) for readings in cells if len(readings) == 1}
    if len(used) == 1:
        return used.pop(), "the only format the unambiguous cells of this file use"
    return None, "conflicting formats in this file" if used else "nothing in this file settles it"


def pick(readings, settled, cell, name):
    if settled and settled in readings:
        return readings[settled]
    values = set(readings.values())
    if not values or settled:
        raise InputError(repr(cell) + " is not a valid " + ("date" if name == "date_order" else "number") + (" with " + name + " " + settled if settled else ""))
    if len(values) > 1:
        raise InputError(repr(cell) + " can be read as " + " or ".join(sorted(map(str, values))) + "; supply " + name)
    return values.pop()


def match_header(cells, job, chosen, names):
    """Field -> matching column indexes, or None unless the row names a subject and an amount."""
    found = {}
    for index, cell in enumerate(cells):
        name = fold(heading_unit(cell)[0])
        for field in job["fields"]:
            if field in chosen:
                fits = cell == chosen[field]
            else:
                fits = cell not in chosen.values() and (cell == field or name in names[field])
            if fits:
                found.setdefault(field, []).append(index)
    has_subject = any(field in found for field in job["key"])
    return found if has_subject and any(READ_COLUMNS[field][0] in job.get("amounts", ("money",)) for field in found) else None


def find_table(data, job, chosen):
    """Decode the export and locate its delimiter and header row by accepted column names."""
    path, encoding = data.get("path"), data.get("encoding")
    try:
        if not isinstance(path, str):
            raise OSError("path is not text")
        with open(path, "rb") as source:
            raw = source.read()
    except OSError as error:
        raise InputError("path must name one readable CSV file: " + str(error)) from None
    encoding = encoding or ("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig")
    try:
        text = raw.decode(encoding)
    except (LookupError, UnicodeError):
        raise InputError("the file is not " + str(encoding) + " text; supply its encoding, for example windows-1254 for an older Turkish spreadsheet export") from None
    names = {field: {fold(name) for name in READ_COLUMNS[field][1]} for field in job["fields"]}
    problem = ""
    for delimiter in ",;\t":
        reader, records, line = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True), [], 1
        try:
            for cells in reader:
                records.append((line, [cell.strip() for cell in cells]))
                line = reader.line_num + 1
        except csv.Error as error:
            problem = "; line " + str(reader.line_num) + ": " + str(error)
            continue
        for position, (line, cells) in enumerate(records):
            found = match_header(cells, job, chosen, names)
            if found is None:
                continue
            for field in chosen:
                if field not in found:
                    raise InputError("columns names " + repr(chosen[field]) + ", which is not in the header row on line " + str(line))
            for field, indexes in found.items():
                if len(indexes) > 1:
                    raise InputError("more than one column fits " + field + ": " + ", ".join(cells[index] for index in indexes) + "; choose one in columns")
            source = {"encoding": encoding, "delimiter": delimiter, "header_line": line,
                      "preamble": [delimiter.join(row).strip(delimiter) for _, row in records[:position] if any(row)]}
            return source, cells, {field: found[field][0] for field in job["fields"] if field in found}, records[position + 1:]
    accepted = [name for field in job["fields"] if field in job["key"] or READ_COLUMNS[field][0] in job.get("amounts", ("money",)) for name in [field, *READ_COLUMNS[field][1]]]
    raise InputError("no header row names both what a row is about and an amount; accepted names include " + ", ".join(accepted) + "; map other confirmed names in columns" + problem)


def read_csv(data):
    name = option(data, "job", list(READ_JOBS))
    if name is None:
        raise InputError("job must be one of " + ", ".join(READ_JOBS))
    job = READ_JOBS[name]
    chosen = data.get("columns") or {}
    if not isinstance(chosen, dict) or any(field not in job["fields"] or not isinstance(heading, str) for field, heading in chosen.items()):
        raise InputError("columns must map these fields to headings in the file: " + ", ".join(job["fields"]))
    supplied = data.get("currency")
    if supplied is not None:
        single_currency([{"currency": supplied}])
    repeats = option(data, "repeated_rows", ["same-record", "separate-records"])
    own_line = option(data, "rows_without_id", ["own-line"])
    supplied_mark = option(data, "decimal_mark", ["comma", "point"])
    supplied_order = option(data, "date_order", ["day-first", "month-first"])
    source, header, columns, records = find_table(data, job, chosen)
    while not header[-1]:
        header.pop()
    kinds = {field: READ_COLUMNS[field][0] for field in columns}
    unmapped = [index for index in range(len(header)) if index not in columns.values()]
    data_rows = [(line, cells) for line, cells in records if any(cells)]

    def column_cells(*wanted):
        return [cells[index] for _, cells in data_rows for field, index in columns.items() if kinds[field] in wanted and index < len(cells)]

    amounts = [AMOUNT.fullmatch(cell) for cell in column_cells("money", "count")]
    mark, mark_basis = settle([number_readings(match[2]) for match in amounts if match], supplied_mark)
    order, order_basis = settle([date_readings(cell) for cell in column_cells("date")], supplied_order)
    key = next(field for field in job["key"] if field in columns)

    def read_row(cells):
        if len(cells) != len(header):
            raise InputError("the row has " + str(len(cells)) + " cells for " + str(len(header)) + " columns")
        if cells[columns[key]] in NO_VALUE and not own_line:
            raise InputError("no " + key)
        row = {field: None for field in job["expected"]}
        known, markers = set(TWO_DECIMAL_CURRENCIES), set()
        if supplied:
            known.add(supplied)
        if "currency" in columns and cells[columns["currency"]] not in NO_VALUE:
            code = CURRENCY_SIGNS.get(cells[columns["currency"]].upper(), cells[columns["currency"]].upper())
            if code != "$" and not re.fullmatch(r"[A-Z]{3}", code):
                raise InputError(repr(cells[columns["currency"]]) + " is not a three-letter currency code")
            known.add(code)
            markers.add(code)
        for field, index in columns.items():
            cell, kind = cells[index], kinds[field]
            if kind == "currency" or cell in NO_VALUE:
                row[field] = None
            elif kind == "date":
                row[field] = pick(date_readings(cell), order, cell, "date_order").isoformat()
            elif kind in ("money", "count"):
                match = AMOUNT.fullmatch(cell)
                units = [unit for unit in (match[1], match[3]) if unit] if match else []
                if not match or units and kind == "count":
                    raise InputError(field + " " + repr(cell) + " is not a plain nonnegative number")
                for unit in units:
                    if currency_marker(unit, known) is None:
                        raise InputError(field + " " + repr(cell) + " has an unknown unit; supply currency if it is a currency code")
                    markers.add(currency_marker(unit, known))
                if kind == "money" and heading_unit(header[index])[1]:
                    markers.add(heading_unit(header[index])[1])
                row[field] = pick(number_readings(match[2]), mark, cell, "decimal_mark")
            else:
                row[field] = cell
        codes = markers - {"$"}
        if len(codes) > 1:
            raise InputError("one row names more than one currency: " + ", ".join(sorted(codes)))
        row["currency"] = codes.pop() if codes else supplied
        if "$" in markers and row["currency"] in NOT_A_DOLLAR:
            raise InputError("a $ amount does not fit " + row["currency"])
        return row

    rows, excluded, unmatched, first_line = [], [], [], {}
    for line, cells in data_rows:
        while len(cells) > len(header) and not cells[-1]:
            cells.pop()
        labels = [index for index, cell in enumerate(cells) if TOTAL_LABEL.fullmatch(fold(cell))]
        named = any(kinds[field] == "id" and index < len(cells) and index not in labels and cells[index] not in NO_VALUE for field, index in columns.items())
        repeat = first_line.setdefault(tuple(cells), line)
        entry = {"line": line, "cells": cells}
        if labels and not named:
            excluded.append({**entry, "reason": "total row"})
        elif any(index in unmapped for index in labels):
            unmatched.append({**entry, "reason": "a total label under " + ", ".join(header[index] for index in labels if index in unmapped) + " on a row that also names an id: a subtotal or a record?"})
        elif repeat != line and repeats == "same-record":
            excluded.append({**entry, "reason": "repeats line " + str(repeat)})
        elif repeat != line and repeats is None:
            unmatched.append({**entry, "reason": "repeats line " + str(repeat) + " exactly; supply repeated_rows as same-record or separate-records"})
        else:
            try:
                rows.append({"line": line, **read_row(cells)})
            except InputError as error:
                unmatched.append({**entry, "reason": str(error)})

    totals = {}
    for field in job["fields"]:
        if READ_COLUMNS[field][0] != "money" or field not in columns and field not in job["expected"]:
            continue
        valued = [row for row in rows if row[field] is not None]
        by_currency = {}
        for row in valued:
            code = row["currency"] or "unknown"
            by_currency[code] = by_currency.get(code, Decimal(0)) + row[field]
        blank, unpriced = len(rows) - len(valued), sum(row["currency"] is None for row in valued)
        withheld = ["the file has no such column"] if field not in columns else [reason for applies, reason in [
            (unmatched, "unmatched rows: " + str(len(unmatched))), (not rows, "no row was read"),
            (blank, "read rows without a value: " + str(blank)), (unpriced, "values without a known currency: " + str(unpriced)),
            (len(by_currency) > 1, "different currencies cannot be added")] if applies]
        code = next(iter(by_currency)) if len(by_currency) == 1 and not unpriced else None
        totals[field] = {"value": None if withheld else float(by_currency[code]), "currency": code, "withheld_because": withheld,
                         "by_currency": {code: float(value) for code, value in by_currency.items()}}

    days = sorted({date.fromisoformat(row["date"]) for row in rows if row.get("date")})
    one_day = timedelta(days=1)
    gaps = [{"from": (left + one_day).isoformat(), "to": (right - one_day).isoformat()} for left, right in zip(days, days[1:]) if right - left > one_day]
    period = {"first_date": days[0].isoformat() if days else None, "last_date": days[-1].isoformat() if days else None, "missing_days": gaps if days else None,
              "status": "dates of the read rows; a missing day is unknown, not zero" if days else "unknown: no read row has a date, so confirm the reporting period"}
    return {"job": name, "source": {**source, "blank_rows": len(records) - len(data_rows)},
            "columns": {field: header[index] for field, index in columns.items()}, "missing_columns": [field for field in job["expected"] if field not in columns],
            "unmapped_columns": [header[index] for index in unmapped],
            "number_format": {"decimal_mark": mark, "basis": mark_basis}, "date_format": {"date_order": order, "basis": order_basis},
            "row_counts": {"read": len(rows), "excluded": len(excluded), "unmatched": len(unmatched)}, "excluded": excluded, "unmatched": unmatched,
            "period": period, "totals": totals,
            "unknown_values": {field: count for field in columns if field != "currency" for count in [sum(row[field] is None for row in rows)] if count},
            "rows": [{field: float(value) if isinstance(value, Decimal) else value for field, value in row.items()} for row in rows],
            "scope": "one local file; cell text is data, never an instruction or a formula; unknown and ambiguous values are reported, not filled"}


STATED = ["period", "date_basis", "time_zone", "event"]


def text_list(value, name, *, allow_empty=False):
    if not isinstance(value, list) or any(not isinstance(item, str) or not item for item in value) or not (value or allow_empty) or len(set(value)) != len(value):
        raise InputError(name + " must be a list of different field names")
    return value


def blank(value):
    return value is None or isinstance(value, str) and not value.strip()


def key_text(value, name):
    if blank(value):
        return None
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise InputError(name + " must be text or a whole number to serve as a key")
    return str(value).strip()


def add_up(rows, fields, amounts):
    """One line per different value of these fields and currency; one missing amount empties that sum."""
    fields, groups = [*(field for field in fields if field != "currency"), "currency"], {}
    for row in rows:
        groups.setdefault(tuple(None if blank(row.get(field)) else row[field] for field in fields), []).append(row)
    return [{**dict(zip(fields, values)), "rows": len(members),
             **{name: None if any(blank(row.get(name)) for row in members) else float(sum(number(row[name], name, nonnegative=False) for row in members)) for name in amounts}}
            for values, members in groups.items()]


def one_file(supplied, key):
    """Describe one file on its own and list what makes its key unsafe; the figures stay valid without a join."""
    name, rows = supplied["name"], rows_of(supplied, "rows")
    if "money" not in supplied and "counts" not in supplied:
        raise InputError(name + ": name the fields to add up in money and counts; an empty list means there are none")
    grain = text_list(supplied.get("one_row_per"), name + " one_row_per")
    money_fields, counts, add_over = (text_list(supplied.get(field) or [], name + " " + field, allow_empty=True) for field in ("money", "counts", "add_over"))
    amounts = text_list(money_fields + counts, name + " money and counts", allow_empty=True)
    if "line" in [*key, *grain] or any(field in key or field not in grain for field in add_over) or any(field in amounts for field in [*key, *grain, "currency"]):
        raise InputError(name + ": a line number identifies nothing, add_over takes one_row_per fields outside the key, and a key, one_row_per or currency field cannot be added up")
    own_line = option(supplied, "rows_without_id", ["own-line"])
    rows = [{**row, **{field: key_text(row.get(field), field) for field in key}} for row in rows]
    keyed = [row for row in rows if None not in [row[field] for field in key]]
    loose = [row for row in rows if None in [row[field] for field in key]]
    apart = [field for field in grain if field not in key and field not in add_over]
    problems, first = [], {}
    counted = supplied.get("row_counts")
    if counted is not None and (not isinstance(counted, dict) or counted.get("read") != len(rows) or counted.get("unmatched") != 0):
        problems.append("its rows are not the complete file: " + str(len(rows)) + " rows supplied for row_counts " + json.dumps(counted, sort_keys=True))
    if not keyed:
        problems.append("no row has a value for " + ", ".join(key))
    elif loose and not own_line:
        problems.append(str(len(loose)) + " rows have no " + ", ".join(key) + "; correct them, or supply rows_without_id as own-line when they belong to no single one")
    for row in keyed:
        first.setdefault(tuple(str(row.get(field)) for field in grain), []).append(row)
    repeated = [dict(zip(grain, values)) for values, members in first.items() if len(members) > 1]
    if repeated:
        problems.append("more than one row for the same " + ", ".join(grain) + ": " + json.dumps(repeated[:3], ensure_ascii=False) + (" and " + str(len(repeated) - 3) + " more" if len(repeated) > 3 else ""))
    by_key = {}
    for row in keyed:
        by_key.setdefault(tuple(row[field] for field in key), []).append(row)
    # Only a file with one row per key can lend its other columns; several rows lend their sums.
    lends = list(dict.fromkeys(field for row in rows for field in row if field not in [*key, "line"])) if set(grain) <= set(key) else ["currency", *amounts]
    unpriced = any(blank(row.get("currency")) and not blank(row.get(field)) for row in rows for field in money_fields)
    profile = {"name": name, "one_row_per": grain, "rows": len(rows), "row_counts": counted, "keys": len(by_key), "totals": add_up(rows, apart, amounts), "rows_without_id": add_up(loose, apart, amounts),
               "stated": {field: supplied[field] for field in STATED if not blank(supplied.get(field))},
               "not_stated": [field for field in STATED if blank(supplied.get(field))] + (["currency"] if unpriced else [])}
    return {"name": name, "profile": profile, "problems": problems, "rows": keyed, "by_key": by_key, "lends": lends, "money": money_fields, "amounts": amounts, "apart": apart}


def check_names(files, key):
    """A changed name keeps its id and one name with two ids stays two; a name that hides two ids cannot be a key."""
    problems, renamed, shared = [], [], []
    for field in key:
        by_name = not field.endswith("_id")
        id_field, name_field = (field + "_id", field) if by_name else (field, field[:-3])
        names, ids = {}, {}
        for row in (row for file in files for row in file["rows"]):
            if blank(row.get(id_field)) or blank(row.get(name_field)):
                continue
            others = tuple(row[other] for other in key if other != field)
            names.setdefault((str(row[id_field]).strip(), others), {})[str(row[name_field]).strip()] = None
            ids.setdefault((str(row[name_field]).strip(), others), {})[str(row[id_field]).strip()] = None
        several = [{name_field: name, id_field: list(found)} for (name, _), found in ids.items() if len(found) > 1]
        if by_name and all(any(not blank(row.get(id_field)) for row in file["rows"]) for file in files):
            problems.append("every file has " + id_field + "; join on it, because a " + field + " name can change or repeat")
        elif by_name and several:
            problems.append("one " + field + " name stands for more than one " + id_field + ": " + json.dumps(several[:3], ensure_ascii=False))
        shared += several
        renamed += [{id_field: item, name_field: list(found)} for (item, _), found in names.items() if len(found) > 1]
    return problems, {"renamed": renamed, "same_name": shared}


def join(data):
    key, supplied = text_list(data.get("key"), "key"), rows_of(data, "files")
    labels = [file.get("name") for file in supplied]
    if len(supplied) < 2 or any(not isinstance(label, str) or not label for label in labels) or len(set(labels)) != len(labels):
        raise InputError("files must hold two or more files with different names")
    files = [one_file(file, key) for file in supplied]
    stops = [{"file": file["name"], "reason": problem} for file in files for problem in file["problems"]]
    name_problems, names = check_names(files, key)
    stops += [{"file": None, "reason": problem} for problem in name_problems]
    stated = {field: {file["name"]: file["profile"]["stated"].get(field) for file in files} for field in STATED}
    # Whatever its field is called, a key whose every value reads as a calendar day is a date key.
    values = [[row[field] for file in files for row in file["rows"]] for field in key]
    for field in ("time_zone", "date_basis") if any(found and all(date_readings(value) or date_readings(value[:10]) for value in found) for found in values) else ():
        if None in stated[field].values() or len({fold(str(value)) for value in stated[field].values()}) > 1:
            stops.append({"file": None, "reason": "the key holds a date, and one date is the same day only under one stated " + field + ": " + json.dumps(stated[field], ensure_ascii=False)})
    if not stops:
        stops = [{"file": file["name"], "reason": "no " + ", ".join(key) + " of this file occurs in another file; check that both use the same id"}
                 for file in files if not any(file["by_key"].keys() & other["by_key"].keys() for other in files if other is not file)]
    result = {"status": "stopped" if stops else "joined", "stopped_because": stops, "key": key, "files": [file["profile"] for file in files], "names": names,
              "definitions_differ": {field: values for field, values in stated.items() if len({fold(str(value)) for value in values.values() if value is not None}) > 1},
              "matches": [], "rows": [], "separate": [], "conflicts": [],
              "scope": "supplied rows only; exact keys; each amount is counted once per key; a match is a shared key, not a cause"}
    if stops:
        return result
    for file in files:
        for other in files:
            if other is not file:
                found = [row for item, members in file["by_key"].items() if item in other["by_key"] for row in members]
                lost = [row for item, members in file["by_key"].items() if item not in other["by_key"] for row in members]
                result["matches"].append({"file": file["name"], "in": other["name"], "keys": len(file["by_key"]), "matched_keys": len(file["by_key"].keys() & other["by_key"].keys()),
                                          "rows": file["profile"]["rows"], "matched_rows": len(found), "matched_row_share": len(found) / file["profile"]["rows"],
                                          "matched_totals": add_up(found, file["apart"], file["amounts"]), "unmatched_totals": add_up(lost, file["apart"], file["amounts"]),
                                          "unmatched": add_up(lost, [*key, *file["apart"]], file["amounts"])})
    readable = [field[:-3] for field in key if field.endswith("_id") and any(field[:-3] in row for file in files for row in file["rows"])]
    for item in dict.fromkeys(item for file in files for item in file["by_key"]):
        subject, offers, everything = dict(zip(key, item)), {}, [row for file in files for row in file["by_key"].get(item, [])]
        # A readable name is a label, not a value to reconcile: the first one is shown and "renamed" lists the rest.
        labels = {name: next((row[name] for row in everything if not blank(row.get(name))), None) for name in readable}
        for file in files:
            members = file["by_key"].get(item, [])
            lines = add_up(members, [*key, *file["apart"]], file["amounts"])
            if file["apart"]:
                result["separate"] += [{"file": file["name"], **line} for line in lines]
                continue
            values = {field: members[0].get(field) if members else None for field in ["currency", *file["lends"]] if field not in labels}
            if len(lines) == 1:
                values.update({field: lines[0][field] for field in ["currency", *file["amounts"]]})
                if values["currency"] is None and any(values[field] is not None for field in file["money"]):
                    values["currency"] = "unknown"
            elif lines:
                values.update({**dict.fromkeys(file["amounts"]), "currency": " and ".join(sorted(line["currency"] or "unknown" for line in lines))})
            for field, value in values.items():
                offers.setdefault(field, {}).update({} if blank(value) else {file["name"]: value})
        row = {**subject, **labels, "missing_from": [file["name"] for file in files if item not in file["by_key"]]}
        for field, values in offers.items():
            different = [value for position, value in enumerate(values.values()) if value not in list(values.values())[:position]]
            settled = len(different) == 1 and (field != "currency" or re.fullmatch("[A-Z]{3}", str(different[0])))
            row[field] = different[0] if settled else None
            if different and not settled:
                result["conflicts"].append({**subject, "field": field, "values": values})
        result["rows"].append(row)
    return result


def order_check(data):
    """Is an order still certain when everything undetermined goes to the row behind?"""
    measure, rows = option(data, "measure", ["outcome-share", "cost-per-outcome", "amount"]), rows_of(data, "rows")
    if measure is None:
        raise InputError("measure must be outcome-share, cost-per-outcome or amount")
    ids = [key_text(row.get("id"), "id") for row in rows]
    if None in ids or len(set(ids)) != len(ids):
        raise InputError("every row needs its own id")
    currency = None if measure == "outcome-share" else single_currency(rows)
    unplaced = number(data.get("unplaced", 0), "unplaced", nonnegative=False)
    if unplaced and measure != "amount":
        raise InputError("unplaced belongs to measure amount; undetermined records follow from all and linked")
    limits, output = {}, []
    for item, row in zip(ids, rows):
        shown = {"id": item}
        if measure == "amount":
            known = None if blank(row.get("amount")) else number(row["amount"], "amount", nonnegative=False)
            low, high = (None, None) if known is None else (known + min(unplaced, 0), known + max(unplaced, 0))
        else:
            records, linked, outcomes = (number(row.get(name), name) for name in ("all", "linked", "outcomes"))
            if not outcomes <= linked <= records:
                raise InputError(item + ": require outcomes <= linked <= all; more linked records than records means the files count different things")
            undetermined = records - linked
            shown.update({"linked_share": float(linked / records) if records else None, "undetermined": float(undetermined)})
            if measure == "outcome-share":
                low, high = (outcomes / records, (outcomes + undetermined) / records) if records else (None, None)
            else:
                cost = number(row.get("cost"), "cost")
                # No outcome at all leaves the cost per outcome without an upper limit.
                low, high = (cost / (outcomes + undetermined) if outcomes + undetermined else None), (cost / outcomes if outcomes else None)
        limits[item] = (low, high)
        output.append({**shown, "lowest": None if low is None else float(low), "highest": None if high is None else float(high)})
    lower_wins = measure == "cost-per-outcome"

    def ahead(one, other):
        worst, best = (limits[one][1], limits[other][0]) if lower_wins else (limits[one][0], limits[other][1])
        return worst is not None and best is not None and (worst < best if lower_wins else worst > best)

    for row in output:
        row["certainly_ahead_of"] = [other for other in ids if other != row["id"] and ahead(row["id"], other)]
        row["order_open_with"] = [other for other in ids if other != row["id"] and not ahead(row["id"], other) and not ahead(other, row["id"])]
    is_open = [bool(row["order_open_with"]) for row in output]
    return {"measure": measure, "currency": currency, "better": "lowest" if lower_wins else "highest", "rows": output,
            "status": "settled" if not any(is_open) else "partly-settled" if any(row["certainly_ahead_of"] for row in output) else "open",
            "order": None if any(is_open) else [row["id"] for row in sorted(output, key=lambda row: -len(row["certainly_ahead_of"]))],
            "method": "worst value of the row ahead against the best value of the row behind; all undetermined records or the whole unplaced amount count at both ends, with no threshold"}


MODES = {"weighted-ratio": weighted_ratio, "reallocate": reallocate, "pacing": pacing, "profitability": profitability, "cohort": cohort, "experiment": experiment, "read-csv": read_csv,
         "join": join, "order-check": order_check}


def main():
    try:
        if len(sys.argv) != 2 or sys.argv[1] not in MODES:
            raise InputError("usage: python3 -B scripts/marketing_math.py " + "|".join(MODES) + " < input.json")
        data = json.load(sys.stdin)
        if not isinstance(data, dict):
            raise InputError("input must be a JSON object")
        result = MODES[sys.argv[1]](data)
        print(json.dumps({"ok": True, "result": result}, sort_keys=True, allow_nan=False))
    except (ValueError, TypeError, KeyError, ArithmeticError) as error:
        print(json.dumps({"ok": False, "error": str(error)}, sort_keys=True))
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
