import csv
import importlib.util
import json
import re
import unittest
from fractions import Fraction
from pathlib import Path

spec = importlib.util.spec_from_file_location('marketing_math', Path(__file__).resolve().parents[1] / 'resources/marketing_math.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class MarketingMathTests(unittest.TestCase):
    def test_weighted_ratio_uses_raw_totals_and_retains_unknown_bucket(self):
        result = m.weighted_ratio({'rows': [{'device': 'desktop', 'clicks': 1, 'impressions': 10}, {'device': 'Unknown', 'clicks': 2, 'impressions': 100}], 'numerator': 'clicks', 'denominator': 'impressions', 'scale': 100})
        self.assertAlmostEqual(result['value'], 3 / 110 * 100)
        self.assertNotAlmostEqual(result['value'], 6)

    def test_zero_is_undefined_and_missing_is_an_error(self):
        self.assertIsNone(m.weighted_ratio({'rows': [{'numerator': 0, 'denominator': 0}]})['value'])
        with self.assertRaises(m.InputError):
            m.weighted_ratio({'rows': [{'numerator': 2}]})

    def test_money_cannot_mix_currencies(self):
        with self.assertRaises(m.InputError):
            m.weighted_ratio({'money': True, 'rows': [{'currency': 'USD', 'numerator': 3, 'denominator': 2}, {'currency': 'EUR', 'numerator': 4, 'denominator': 2}]})

    def test_shared_budget_entities_and_infeasible_constraints(self):
        base = {'currency': 'USD', 'id': 'shared-1', 'current': 50, 'minimum': 40, 'maximum': 60, 'weight': 1}
        with self.assertRaises(m.InputError):
            m.reallocate({'total': 100, 'budgets': [base, base]})
        with self.assertRaises(m.InputError):
            m.reallocate({'total': 100, 'budgets': [base]})

    def test_reallocation_preserves_total_frozen_caps_and_cent_rounding(self):
        rows = [{'id': name, 'currency': 'USD', 'current': current, 'minimum': low, 'maximum': high, 'weight': weight, 'frozen': frozen} for name, current, low, high, weight, frozen in [('a', 33.34, 10, 90, 1, False), ('b', 33.33, 10, 35, 1, False), ('c', 33.33, 0, 99, 20, True)]]
        result = m.reallocate({'total': 100, 'budgets': rows})
        proposed = {row['id']: row['proposed'] for row in result['allocation']}
        self.assertEqual(proposed, {'a': 33.34, 'b': 33.33, 'c': 33.33})
        self.assertEqual(round(sum(proposed.values()), 2), 100)
        self.assertEqual(round(sum(row['delta'] for row in result['allocation']), 2), 0)

    def test_pacing_exposes_scenarios_and_overspend(self):
        result = m.pacing({'currency': 'USD', 'period_budget': 1000, 'spent': 1200, 'elapsed_days': 10, 'period_days': 20, 'future_daily_min': 50, 'future_daily_max': 100})
        self.assertEqual(result['remaining_budget'], -200)
        self.assertEqual(result['over_budget'], 200)
        self.assertIsNone(result['required_future_daily'])
        self.assertEqual(result['scenario_min'], 1700)
        self.assertEqual(result['scenario_max'], 2200)
        with self.assertRaises(m.InputError):
            m.pacing({'currency': 'USD', 'period_budget': 1000, 'spent': 1200, 'elapsed_days': 0, 'period_days': 20, 'future_daily_min': 50, 'future_daily_max': 100})

    def test_pacing_daily_target_on_both_sides_of_the_budget_and_period_limits(self):
        def pace(spent, elapsed):
            result = m.pacing({'currency': 'TRY', 'period_budget': 1000, 'spent': spent, 'elapsed_days': elapsed, 'period_days': 20})
            return result['remaining_budget'], result['over_budget'], result['required_future_daily']
        self.assertEqual(pace('999.90', 10), (0.1, 0, 0.01))
        self.assertEqual(pace(1000, 10), (0, 0, 0))
        self.assertEqual(pace('1000.01', 10), (-0.01, 0.01, None))
        self.assertEqual(pace(1200, 10), (-200, 200, None))
        for spent, remaining, over in [(800, 200, 0), (1000, 0, 0), (1200, -200, 200)]:
            self.assertEqual(pace(spent, 20), (remaining, over, None))
        self.assertEqual(pace(800, '19.5'), (200, 0, 400))

    def test_pacing_can_report_core_metrics_without_optional_scenarios(self):
        data = {'currency': 'USD', 'period_budget': 1000, 'spent': 200, 'elapsed_days': 10, 'period_days': 20}
        result = m.pacing(data)
        self.assertEqual(result['linear_projection'], 400)
        self.assertEqual(result['required_future_daily'], 80)
        self.assertEqual(result['over_budget'], 0)
        self.assertIsNone(result['scenario_min'])
        self.assertIsNone(result['scenario_max'])
        self.assertEqual(result['scenario_status'], 'unavailable-no-future-bounds')
        with self.assertRaises(m.InputError):
            m.pacing({**data, 'future_daily_min': 10})

    def test_pacing_keeps_full_days_today_and_overspend_apart(self):
        data = {'currency': 'TRY', 'period_budget': 14000, 'spent': 6000, 'elapsed_days': 6, 'period_days': 14, 'spent_today': 240}
        result = m.pacing(data)
        self.assertEqual((result['remaining_budget'], result['required_future_daily'], result['planned_to_date']), (8000, 1000, 6000))
        self.assertEqual((result['spent_today'], result['current_balance'], result['over_budget']), (240, 7760, 0))
        without = m.pacing({**data, 'spent_today': None})
        self.assertEqual((without['remaining_budget'], without['required_future_daily']), (8000, 1000))
        self.assertIsNone(without['current_balance'])
        # Today's spend can exceed the budget while the last complete day was still inside it.
        crossed = m.pacing({**data, 'period_budget': 6100})
        self.assertEqual((crossed['remaining_budget'], crossed['current_balance'], crossed['over_budget']), (100, -140, 140))
        self.assertIsNone(crossed['required_future_daily'])

    def dated(self, **changes):
        spend = [500, 700, 0, 800, 90]
        rows = [{'date': '2026-11-%02d' % (4 + index), 'currency': 'GBP', 'spend': amount} for index, amount in enumerate(spend)]
        data = {'currency': 'GBP', 'period_budget': 6000, 'period_start': '2026-11-04', 'period_end': '2026-11-13', 'last_complete_day': '2026-11-07', 'daily_spend': rows, **changes}
        return m.pacing({name: value for name, value in data.items() if value is not None})

    def test_dated_pacing_counts_complete_days_and_equals_the_summary_form(self):
        result = self.dated()
        self.assertEqual(result['period'], {'start': '2026-11-04', 'end': '2026-11-13', 'last_complete_day': '2026-11-07', 'outside_rows': 0, 'outside_spend': 0})
        summary = m.pacing({'currency': 'GBP', 'period_budget': 6000, 'spent': 2000, 'elapsed_days': 4, 'period_days': 10, 'spent_today': 90})
        self.assertEqual({**result, 'period': None}, summary)
        self.assertEqual((result['remaining_budget'], result['current_balance'], result['required_future_daily']), (4000, 3910, 666.67))
        two_campaigns = self.dated(daily_spend=[{'date': day, 'campaign_id': campaign, 'currency': 'GBP', 'spend': 125.25} for day in ('2026-11-04', '2026-11-05', '2026-11-06', '2026-11-07') for campaign in 'ab'])
        self.assertEqual((two_campaigns['spent'], two_campaigns['spent_today'], two_campaigns['current_balance']), (1002, None, None))

    def test_dated_pacing_does_not_guess_the_cutoff_or_a_missing_day(self):
        rows = [{'date': '2026-11-04', 'currency': 'GBP', 'spend': 500}, {'date': '2026-11-06', 'currency': 'GBP', 'spend': 90}]
        for changes, message in [({'last_complete_day': None}, 'last_complete_day is unknown'), ({'last_complete_day': '2026-11-06'}, 'after the partial day 2026-11-07: 2026-11-08'),
                                 ({'daily_spend': rows, 'last_complete_day': '2026-11-06'}, 'no spend row for 2026-11-05; a missing day is unknown, not zero'),
                                 ({'last_complete_day': '2026-11-09'}, 'no spend row for 2026-11-09'),
                                 ({'last_complete_day': '2026-11-03'}, 'at least one complete day'), ({'period_end': '2026-11-01'}, 'period_start <= period_end'),
                                 ({'daily_spend': [{**rows[0], 'spend': None}]}, 'spend on 2026-11-04 is missing'), ({'daily_spend': [{**rows[0], 'currency': 'EUR'}]}, 'one explicit currency'),
                                 ({'daily_spend': [{**rows[0], 'budget_id': 'x'}, {**rows[1], 'budget_id': 'y'}]}, 'more than one budget_id'),
                                 ({'spent': 2000}, 'send one form'), ({'period_start': '04.11.2026'}, 'period_start must be a YYYY-MM-DD date')]:
            with self.assertRaisesRegex(m.InputError, message):
                self.dated(**changes)

    def test_dated_pacing_after_the_period_and_outside_rows(self):
        ended = self.dated(period_end='2026-11-06', last_complete_day='2026-11-07', period_budget=1000)
        self.assertEqual((ended['spent'], ended['over_budget'], ended['remaining_budget']), (1200, 200, -200))
        self.assertEqual((ended['period']['last_complete_day'], ended['period']['outside_rows'], ended['period']['outside_spend']), ('2026-11-06', 2, 890))
        self.assertIsNone(ended['required_future_daily'])

    def test_supplied_day_weights_replace_equal_days_only_when_given(self):
        # 2026-11-07 and 2026-11-08 are a weekend: 8 working days in the period, 3 of them complete.
        working = self.dated(day_weights={'saturday': 0, 'sunday': 0})
        self.assertEqual((working['elapsed_days'], working['period_days'], working['planned_to_date']), (3, 8, 2250))
        self.assertEqual((working['required_future_daily'], working['linear_projection']), (800, 5333.33))
        # A dated weight beats its weekday: 2026-11-13 is a Friday worth three days.
        peak = self.dated(day_weights={'saturday': 0, 'sunday': 0, 'friday': 1, '2026-11-13': 3})
        self.assertEqual((peak['period_days'], peak['required_future_daily']), (10, 571.43))
        off = [row for row in [{'date': '2026-11-%02d' % day, 'currency': 'GBP', 'spend': 300} for day in range(4, 10)] if row['date'] not in ('2026-11-07', '2026-11-08')]
        self.assertEqual(self.dated(daily_spend=off, last_complete_day='2026-11-08', day_weights={'saturday': 0, 'sunday': 0})['spent'], 900)
        before_first = self.dated(daily_spend=[{'date': '2026-11-04', 'currency': 'GBP', 'spend': 0}], last_complete_day='2026-11-04', day_weights={'2026-11-04': 0})
        self.assertEqual((before_first['linear_projection'], before_first['required_future_daily']), (None, 666.67))
        for weights, message in [({'saturdays': 0}, 'saturdays'), ({'monday': -1}, 'day_weights monday'), (dict.fromkeys(m.WEEKDAY_NAMES, 0), 'positive weight'), ([1], 'must map')]:
            with self.assertRaisesRegex(m.InputError, message):
                self.dated(day_weights=weights)

    def test_profitability_includes_supplied_costs_not_only_roas(self):
        result = m.profitability({'products': [{'id': 'p1', 'currency': 'USD', 'gross_revenue': 1000, 'discounts': 100, 'refunds': 50, 'cost_of_goods': 500, 'fulfilment': 100, 'payment_fees': 20, 'ad_spend': 200}]})
        self.assertEqual(result['products'][0]['net_revenue'], 850)
        self.assertEqual(result['total_contribution_after_ads'], 30)
        self.assertAlmostEqual(result['products'][0]['observed_roas'], 4.25)

    def product(self, name, *amounts):
        return {'id': name, 'currency': 'TRY', **dict(zip(m.LEDGER, amounts))}

    def test_profitability_names_gross_and_net_roas_and_contribution_before_and_after_ads(self):
        result = m.profitability({'products': [self.product('p1', 6000, 0, 1000, 3000, 600, 150, 1500)]})
        [row] = result['products']
        self.assertEqual((row['gross_revenue'], row['net_revenue'], row['ad_spend']), (6000, 5000, 1500))
        self.assertEqual((row['gross_roas'], round(row['net_roas'], 2), row['break_even_net_roas']), (4, 3.33, 4))
        self.assertEqual((row['contribution_before_ads'], row['contribution_after_ads']), (1250, -250))
        self.assertEqual(row['observed_roas'], row['net_roas'])
        self.assertEqual(result['totals'], {name: value for name, value in row.items() if name not in ('id', 'observed_roas')})
        self.assertEqual((result['missing_amounts'], result['source_check'], result['totals_with_unallocated']), ([], {}, None))
        self.assertFalse([name for name in [*result, *row] if 'profit' in name])

    def test_break_even_needs_positive_contribution_before_ads_and_roas_needs_spend(self):
        loss, even, unadvertised = m.profitability({'products': [self.product('loss', 1000, 0, 0, 900, 100, 50, 200), self.product('even', 1000, 0, 0, 900, 50, 50, 200), self.product('free', 1000, 0, 0, 500, 0, 0, 0)]})['products']
        self.assertEqual((loss['contribution_before_ads'], loss['break_even_net_roas']), (-50, None))
        self.assertEqual((even['contribution_before_ads'], even['break_even_net_roas']), (0, None))
        self.assertEqual((unadvertised['gross_roas'], unadvertised['net_roas'], unadvertised['contribution_after_ads'], unadvertised['break_even_net_roas']), (None, None, 500, 2))

    def test_missing_amount_empties_only_what_needs_it(self):
        full, no_fee, no_refund, no_ads = self.product('full', 900, 0, 100, 300, 50, 10, 200), self.product('fee', 900, 0, 100, 300, 50, '', 200), self.product('refund', 900, 0, None, 300, 50, 10, 200), self.product('ads', 900, 0, 100, 300, 50, 10)
        result = m.profitability({'products': [full, no_fee, no_refund, no_ads]})
        lines = {row['id']: row for row in result['products']}
        self.assertEqual(lines['full']['contribution_after_ads'], 240)
        self.assertEqual((lines['fee']['net_revenue'], lines['fee']['net_roas'], lines['fee']['contribution_before_ads'], lines['fee']['contribution_after_ads']), (800, 4, None, None))
        self.assertEqual((lines['refund']['gross_roas'], lines['refund']['net_revenue'], lines['refund']['net_roas'], lines['refund']['contribution_after_ads']), (4.5, None, None, None))
        self.assertEqual((lines['ads']['contribution_before_ads'], lines['ads']['gross_roas'], lines['ads']['contribution_after_ads']), (440, None, None))
        self.assertEqual(result['missing_amounts'], [{'id': 'fee', 'fields': ['payment_fees']}, {'id': 'refund', 'fields': ['refunds']}, {'id': 'ads', 'fields': ['ad_spend']}])
        self.assertEqual((result['totals']['gross_revenue'], result['totals']['net_revenue'], result['total_contribution_after_ads']), (3600, None, None))
        for bad in [-1, 'n/a', True]:
            with self.assertRaises(m.InputError):
                m.profitability({'products': [{**full, 'fulfilment': bad}]})

    def test_source_totals_keep_the_unallocated_part_on_its_own_line(self):
        products = [self.product('p1', 6000, 0, 1000, 3000, 600, 150, 1500), self.product('p2', 4000, 200, 300, 1500, 400, 100, 500)]
        alone = m.profitability({'products': products})
        result = m.profitability({'products': products, 'source_totals': {'refunds': 1450, 'ad_spend': 2600, 'cost_of_goods': 4500}})
        self.assertEqual({name: (check['products_total'], check['source_total'], check['unallocated'], check['status']) for name, check in result['source_check'].items()},
                         {'refunds': (1300, 1450, 150, 'unallocated'), 'ad_spend': (2000, 2600, 600, 'unallocated'), 'cost_of_goods': (4500, 4500, 0, 'matches')})
        # The lines per product and their total do not move; only the separate total carries the 750.
        self.assertEqual((result['products'], result['totals']), (alone['products'], alone['totals']))
        self.assertEqual((result['total_contribution_after_ads'], result['totals_with_unallocated']['contribution_after_ads']), (750, 0))
        self.assertEqual((result['totals']['gross_roas'], round(result['totals_with_unallocated']['gross_roas'], 4)), (5, 3.8462))

    def test_source_totals_that_cannot_be_settled_give_no_combined_total(self):
        products = [self.product('p1', 6000, 0, 1000, 3000, 600, 150, 1500), self.product('p2', 4000, 200, 300, '', 400, 100, 500)]
        over = m.profitability({'products': products[:1], 'source_totals': {'ad_spend': 1400}})
        self.assertEqual((over['source_check']['ad_spend']['unallocated'], over['source_check']['ad_spend']['status'], over['totals_with_unallocated']), (-100, 'products-exceed-source', None))
        # The gap would contain the missing cost, so it is neither unallocated nor a way to fill it in.
        hidden = m.profitability({'products': products, 'source_totals': {'cost_of_goods': 5000}})
        self.assertEqual((hidden['source_check']['cost_of_goods']['unallocated'], hidden['source_check']['cost_of_goods']['status'], hidden['totals_with_unallocated']), (None, 'unknown-product-amount-missing', None))
        for source in [{'overhead': 10}, {'refunds': None}, {'refunds': -1}, [100]]:
            with self.assertRaises(m.InputError):
                m.profitability({'products': products, 'source_totals': source})

    def test_cohort_requires_common_mature_horizon(self):
        rows = [{'id': 'jan', 'currency': 'USD', 'customers': 100, 'observed_days': 90, 'revenue_at_common_horizon': 5000, 'acquisition_cost': 2000}]
        self.assertEqual(m.cohort({'common_observed_days': 30, 'cohorts': rows})['cohorts'][0]['observed_revenue_per_customer'], 50)
        with self.assertRaises(m.InputError):
            m.cohort({'common_observed_days': 120, 'cohorts': rows})

    def test_experiment_normal_interval_is_inconclusive(self):
        result = m.experiment({'control_trials': 1000, 'control_successes': 100, 'treatment_trials': 1000, 'treatment_successes': 110})
        self.assertEqual(result['status'], 'inconclusive')
        self.assertAlmostEqual(result['difference'], .01)
        self.assertAlmostEqual(result['ci_low'], -.016867, places=5)
        self.assertAlmostEqual(result['ci_high'], .036867, places=5)

    def test_experiment_plan_is_explicit_binary_approximation(self):
        result = m.experiment({'mode': 'plan', 'baseline_rate': .1, 'target_rate': .12, 'alpha': .05, 'power': .8})
        self.assertTrue(3830 <= result['approximate_per_arm'] <= 3850)
        self.assertEqual(result['approximate_total'], 2 * result['approximate_per_arm'])

    def test_fractional_credits_cannot_be_bernoulli_success_counts(self):
        with self.assertRaises(m.InputError):
            m.experiment({'control_trials': 1000, 'control_successes': 100.4, 'treatment_trials': 1000, 'treatment_successes': 110})
        result = m.experiment({'control_trials': 10, 'control_successes': 1, 'treatment_trials': 10, 'treatment_successes': 2})
        self.assertIsNone(result['ci_low'])
        self.assertEqual(result['status'], 'unsupported-sparse-normal-approximation')

    def test_reallocation_rejects_unsupported_minor_units_and_changed_total(self):
        row = {'id': 'a', 'currency': 'JPY', 'current': 1, 'minimum': 0, 'maximum': 2, 'weight': 1}
        with self.assertRaises(m.InputError):
            m.reallocate({'total': 1, 'budgets': [row]})
        for currency in ['KWD', 'BHD']:
            with self.assertRaises(m.InputError):
                m.reallocate({'total': 1, 'budgets': [{**row, 'currency': currency}]})
        with self.assertRaises(m.InputError):
            m.reallocate({'total': 100, 'budgets': [{**row, 'currency': 'USD', 'current': 75, 'maximum': 100}]})

    def test_extreme_probabilities_and_nonrepresentable_numbers_fail_explicitly(self):
        with self.assertRaises(m.InputError):
            m.experiment({'alpha': 1e-40, 'control_trials': 1000, 'control_successes': 100, 'treatment_trials': 1000, 'treatment_successes': 110})
        with self.assertRaises(m.InputError):
            m.number('1e1000', 'huge')
        with self.assertRaises(m.InputError):
            m.weighted_ratio({'rows': [None]})

    def test_invalid_nonfinite_boolean_and_negative_values_fail(self):
        for value in ['NaN', 'Infinity', True, -1, None]:
            with self.assertRaises(m.InputError):
                m.number(value, 'value')


# Two fictional files on one key: campaign spend and an aggregated CRM export with one row per campaign and stage.
def spend_file(rows=None, **changes):
    rows = rows or [('A', 'Spring', 1000), ('B', 'Search', 600)]
    return {'name': 'ads', 'one_row_per': ['campaign_id'], 'money': ['spend'], 'time_zone': 'UTC',
            'rows': [{'campaign_id': item, 'campaign': name, 'currency': 'TRY', 'spend': spend} for item, name, spend in rows], **changes}


def crm_file(rows=None, **changes):
    rows = rows or [('A', 'lead', 80, None), ('A', 'won', 9, 4500), ('B', 'lead', 40, None), ('B', 'won', 6, 3000)]
    return {'name': 'crm', 'one_row_per': ['campaign_id', 'stage'], 'counts': ['leads'], 'money': ['value'], 'time_zone': 'UTC',
            'rows': [{'campaign_id': item, 'stage': stage, 'currency': 'TRY', 'leads': leads, 'value': value} for item, stage, leads, value in rows], **changes}


def join(*files, key=('campaign_id',)):
    return m.join({'key': list(key), 'files': list(files)})


class JoinTests(unittest.TestCase):
    def match(self, result, name, other):
        return next(row for row in result['matches'] if (row['file'], row['in']) == (name, other))

    def stop(self, result, text):
        """A stopped join gives no combined figure and keeps each file's own totals."""
        self.assertEqual(result['status'], 'stopped')
        self.assertIn(text, ' '.join(row['reason'] for row in result['stopped_because']))
        self.assertEqual([result[field] for field in ('rows', 'separate', 'matches', 'conflicts')], [[], [], [], []])
        self.assertTrue(all(file['totals'] for file in result['files']))

    def test_spend_matched_by_two_stages_is_counted_once(self):
        result = join(spend_file([('A', 'Spring', 1000)]), crm_file([('A', 'lead', 80, None), ('A', 'won', 9, 4500)]))
        self.assertEqual([(row['campaign_id'], row['spend']) for row in result['rows']], [('A', 1000)])
        self.assertEqual([(row['stage'], row['leads'], row['value']) for row in result['separate']], [('lead', 80, None), ('won', 9, 4500)])
        self.assertEqual(result['files'][0]['totals'], [{'currency': 'TRY', 'rows': 1, 'spend': 1000}])
        self.assertEqual([(row['stage'], row['leads']) for row in result['files'][1]['totals']], [('lead', 80), ('won', 9)])

    def test_stages_are_added_only_when_the_request_says_so(self):
        days = {'name': 'daily', 'one_row_per': ['campaign_id', 'date'], 'money': ['spend'], 'rows': [{'campaign_id': 'A', 'date': '2026-10-0' + str(day), 'currency': 'TRY', 'spend': 100 * day} for day in (1, 2)]}
        budget = {'name': 'budget', 'one_row_per': ['campaign_id'], 'money': ['period_budget'], 'rows': [{'campaign_id': 'A', 'currency': 'TRY', 'period_budget': 900, 'end_date': '2026-10-09'}]}
        apart, added = join(budget, days), join(budget, {**days, 'add_over': ['date']})
        self.assertEqual([(row['date'], row['spend']) for row in apart['separate']], [('2026-10-01', 100), ('2026-10-02', 200)])
        self.assertNotIn('spend', apart['rows'][0])
        self.assertEqual((added['separate'], added['rows']), ([], [{'campaign_id': 'A', 'missing_from': [], 'currency': 'TRY', 'period_budget': 900, 'end_date': '2026-10-09', 'spend': 300}]))

    def test_match_rate_both_ways_with_unmatched_rows_and_amounts(self):
        leads = {'name': 'leads', 'one_row_per': ['lead_id'], 'counts': [], 'rows': [{'lead_id': 'l%03d' % number, 'campaign_id': 'A'} for number in range(100)]}
        crm = {'name': 'crm', 'one_row_per': ['lead_id'], 'money': ['value'], 'rows': [{'lead_id': 'l%03d' % number, 'currency': 'TRY', 'value': 10} for number in range(20, 103)]}
        result = join(leads, crm, key=['lead_id'])
        there, back = self.match(result, 'leads', 'crm'), self.match(result, 'crm', 'leads')
        self.assertEqual((there['rows'], there['matched_rows'], there['matched_row_share'], len(there['unmatched'])), (100, 80, 0.8, 20))
        self.assertEqual((back['rows'], back['matched_rows'], back['matched_totals'], back['unmatched_totals']), (83, 80, [{'currency': 'TRY', 'rows': 80, 'value': 800}], [{'currency': 'TRY', 'rows': 3, 'value': 30}]))
        self.assertEqual([row['lead_id'] for row in back['unmatched']], ['l100', 'l101', 'l102'])

    def test_repeated_blank_or_absent_key_stops_the_join_and_keeps_each_file(self):
        self.stop(join(spend_file([('A', 'Spring', 1000), ('A', 'Spring', 250)]), crm_file()), 'more than one row for the same campaign_id: [{"campaign_id": "A"}]')
        self.stop(join(spend_file(), crm_file([('A', 'won', 9, 1), ('A', 'won', 8, 1)])), 'more than one row for the same campaign_id, stage')
        self.stop(join(spend_file([('A', 'Spring', 1000), (' ', 'Search', 600)]), crm_file()), '1 rows have no campaign_id')
        self.stop(join(spend_file(), crm_file([(None, 'won', 9, 1)])), 'no row has a value for campaign_id')
        self.stop(join(spend_file(), crm_file([('111', 'won', 9, 1)])), 'no campaign_id of this file occurs in another file')
        stopped = join(spend_file([('A', 'Spring', 1000), ('A', 'Spring', 250)]), crm_file())
        self.assertEqual(stopped['files'][0]['totals'], [{'currency': 'TRY', 'rows': 2, 'spend': 1250}])

    def test_rows_that_belong_to_no_id_stay_their_own_line_when_confirmed(self):
        result = join(spend_file([('A', 'Spring', 1000), (None, None, 200)], rows_without_id='own-line'), crm_file())
        self.assertEqual(result['files'][0]['rows_without_id'], [{'currency': 'TRY', 'rows': 1, 'spend': 200}])
        self.assertEqual(result['files'][0]['totals'], [{'currency': 'TRY', 'rows': 2, 'spend': 1200}])
        self.assertEqual([(row['campaign_id'], row['spend']) for row in result['rows']], [('A', 1000), ('B', None)])
        self.assertEqual(self.match(result, 'ads', 'crm')['matched_row_share'], 0.5)

    def test_a_changed_name_keeps_its_id_and_one_name_with_two_ids_stays_two(self):
        named = crm_file()
        for row in named['rows']:
            row['campaign'] = {'A': 'Spring 2026', 'B': 'Search'}[row['campaign_id']]
        result = join(spend_file(), named)
        self.assertEqual(result['names'], {'renamed': [{'campaign_id': 'A', 'campaign': ['Spring', 'Spring 2026']}], 'same_name': []})
        self.assertEqual([(row['campaign_id'], row['campaign'], row['spend']) for row in result['rows']], [('A', 'Spring', 1000), ('B', 'Search', 600)])
        twins = join(spend_file([('A', 'Brand', 1000), ('B', 'Brand', 600)]), crm_file())
        self.assertEqual([(row['campaign_id'], row['spend']) for row in twins['rows']], [('A', 1000), ('B', 600)])
        self.assertEqual(twins['names']['same_name'], [{'campaign': 'Brand', 'campaign_id': ['A', 'B']}])

    def test_a_name_is_a_key_only_without_an_id_and_only_for_one_entity(self):
        by_name = {'name': 'crm', 'one_row_per': ['campaign'], 'counts': ['won'], 'rows': [{'campaign': 'Brand', 'won': 9}]}
        ads = lambda rows: spend_file(rows, one_row_per=['campaign_id', 'campaign'], add_over=['campaign_id'])
        self.stop(join(ads([('A', 'Brand', 1000), ('B', 'Brand', 600)]), by_name, key=['campaign']), 'one campaign name stands for more than one campaign_id')
        self.assertEqual(join(ads([('A', 'Brand', 1000), ('B', 'Search', 600)]), by_name, key=['campaign'])['rows'][0], {'campaign': 'Brand', 'missing_from': [], 'currency': 'TRY', 'spend': 1000, 'won': 9})
        by_name['rows'][0]['campaign_id'] = 'A'
        self.stop(join(ads([('A', 'Brand', 1000)]), by_name, key=['campaign']), 'every file has campaign_id; join on it')

    def test_a_date_key_needs_one_time_zone_and_date_basis(self):
        def day(name, zone, basis, field='date', value='2026-10-01'):
            return {'name': name, 'one_row_per': [field], 'counts': ['orders'], 'time_zone': zone, 'date_basis': basis, 'rows': [{field: value, 'orders': 5}]}
        self.assertEqual(join(day('ads', 'UTC', 'order'), day('crm', 'utc', 'order'), key=['date'])['status'], 'joined')
        self.stop(join(day('ads', 'UTC', 'order'), day('crm', 'Europe/Istanbul', 'order'), key=['date']), 'one stated time_zone')
        self.stop(join(day('ads', 'UTC', 'order'), day('crm', None, 'order'), key=['date']), 'one stated time_zone')
        self.stop(join(day('ads', None, 'order'), day('crm', None, 'order'), key=['date']), 'one stated time_zone')
        self.stop(join(day('ads', 'UTC', 'click'), day('crm', 'UTC', 'order'), key=['date']), 'one stated date_basis')
        for value in ('2026-10-01', '01.10.2026', '1 Oct 2026', '2026-10-01T22:40:00Z'):
            self.stop(join(day('ads', 'UTC', 'order', 'order_day', value), day('crm', 'Europe/Istanbul', 'order', 'order_day', value), key=['order_day']), 'one stated time_zone')
        without_date = join(spend_file(), crm_file(time_zone='Europe/Istanbul'))
        self.assertEqual((without_date['status'], without_date['definitions_differ']), ('joined', {'time_zone': {'ads': 'UTC', 'crm': 'Europe/Istanbul'}}))
        self.assertEqual(without_date['files'][0]['not_stated'], ['period', 'date_basis', 'event'])

    def test_a_key_of_several_fields_is_compared_whole(self):
        def terms(name, amount, *rows):
            return {'name': name, 'one_row_per': ['query', 'ad_group_id'], 'counts': [amount], 'rows': [{'query': query, 'ad_group_id': group, 'ad_group': 'General', amount: value} for query, group, value in rows]}
        key = ['query', 'ad_group_id']
        # A query can look like a date without making the key a date, and typed ids may be numbers or carry spaces.
        result = join(terms('terms', 'clicks', ('2026-10-01', 1, 9), ('planner', 2, 4)), terms('sales', 'conversions', ('2026-10-01', ' 1 ', 3), ('planner', '3', 1)), key=key)
        self.assertEqual([(row['query'], row['ad_group_id'], row['clicks'], row['conversions']) for row in result['rows']], [('2026-10-01', '1', 9, 3), ('planner', '2', 4, None), ('planner', '3', None, 1)])
        self.assertEqual(result['names'], {'renamed': [], 'same_name': [{'ad_group': 'General', 'ad_group_id': ['2', '3']}]})
        self.stop(join(terms('terms', 'clicks', ('planner', None, 9), ('planner', 2, 4)), terms('sales', 'conversions', ('planner', 2, 3)), key=key), '1 rows have no query, ad_group_id')

    def test_a_blank_never_overwrites_and_two_values_are_never_chosen_between(self):
        def product(name, **values):
            return {'name': name, 'one_row_per': ['product_id'], 'money': list(values), 'rows': [{'product_id': 's1', 'currency': 'EUR', **values}]}
        result = join(product('sales', gross_revenue=100, cost_of_goods=None), product('costs', cost_of_goods=40, gross_revenue=''), key=['product_id'])
        self.assertEqual(result['rows'], [{'product_id': 's1', 'missing_from': [], 'currency': 'EUR', 'gross_revenue': 100, 'cost_of_goods': 40}])
        clash = join(product('sales', gross_revenue=100), product('ledger', gross_revenue=90), key=['product_id'])
        self.assertIsNone(clash['rows'][0]['gross_revenue'])
        self.assertEqual(clash['conflicts'], [{'product_id': 's1', 'field': 'gross_revenue', 'values': {'sales': 100, 'ledger': 90}}])

    def test_currencies_are_never_added_or_assumed(self):
        other = crm_file([('A', 'won', 9, 4500)], one_row_per=['campaign_id'])
        other['rows'][0]['currency'] = 'EUR'
        mixed = join(spend_file(), other)
        self.assertIsNone(mixed['rows'][0]['currency'])
        self.assertEqual(mixed['conflicts'], [{'campaign_id': 'A', 'field': 'currency', 'values': {'ads': 'TRY', 'crm': 'EUR'}}])
        other['rows'][0]['currency'] = None
        unknown = join(spend_file(), other)
        self.assertEqual((unknown['rows'][0]['currency'], unknown['files'][1]['not_stated'][-1]), (None, 'currency'))
        two = spend_file([('A', 'Spring', 1000), ('A', 'Spring', 50)], one_row_per=['campaign_id', 'site'], add_over=['site'])
        two['rows'][1].update(currency='EUR', site='x')
        inside = join(two, crm_file())
        self.assertEqual((inside['rows'][0]['currency'], inside['rows'][0]['spend']), (None, None))
        self.assertEqual([(row['currency'], row['spend']) for row in inside['files'][0]['totals']], [('TRY', 1000), ('EUR', 50)])

    def test_incomplete_rows_and_unusable_requests_are_refused(self):
        self.assertEqual(join(spend_file(row_counts={'read': 2, 'excluded': 1, 'unmatched': 0}), crm_file())['status'], 'joined')
        for counts in [{'read': 3, 'excluded': 0, 'unmatched': 0}, {'read': 2, 'excluded': 0, 'unmatched': 1}]:
            self.stop(join(spend_file(row_counts=counts), crm_file()), 'its rows are not the complete file')
        bad = [spend_file(one_row_per=None), spend_file(money='spend'), spend_file(money=['campaign_id']), spend_file(add_over=['campaign_id']), spend_file(one_row_per=['campaign_id', 'line']), spend_file(name='crm'),
               spend_file(rows_without_id='drop'), {key: value for key, value in spend_file().items() if key != 'money'}]
        for file in bad:
            with self.assertRaises(m.InputError, msg=file):
                join(file, crm_file())
        for request in [{'files': [spend_file(), crm_file()]}, {'key': [], 'files': [spend_file(), crm_file()]}, {'key': ['campaign_id'], 'files': [spend_file()]}]:
            with self.assertRaises(m.InputError):
                m.join(request)


class OrderCheckTests(unittest.TestCase):
    def leads(self, measure, *rows):
        return m.order_check({'measure': measure, 'rows': [dict(zip(['id', 'all', 'linked', 'outcomes', 'cost', 'currency'], [*row, 'TRY'])) for row in rows]})

    def test_undetermined_records_stay_visible_and_can_keep_an_order_open(self):
        result = self.leads('outcome-share', ('A', 100, 80, 40, 1000), ('B', 100, 95, 50, 1000))
        self.assertEqual([(row['linked_share'], row['undetermined'], row['lowest'], row['highest']) for row in result['rows']], [(0.8, 20, 0.4, 0.6), (0.95, 5, 0.5, 0.55)])
        self.assertEqual((result['status'], result['order'], result['rows'][0]['order_open_with']), ('open', None, ['B']))
        self.assertEqual(self.leads('outcome-share', ('A', 100, 80, 40, 1000))['rows'][0]['undetermined'], 20)

    def test_an_order_that_survives_the_worst_case_is_settled_and_the_rest_is_not(self):
        result = self.leads('outcome-share', ('A', 100, 80, 10, 1000), ('B', 100, 90, 45, 1000), ('C', 100, 90, 40, 1000))
        self.assertEqual((result['status'], result['order']), ('partly-settled', None))
        self.assertEqual({row['id']: (row['certainly_ahead_of'], row['order_open_with']) for row in result['rows']}, {'A': ([], []), 'B': (['A'], ['C']), 'C': (['A'], ['B'])})
        self.assertEqual(self.leads('outcome-share', ('A', 100, 80, 10, 1000), ('B', 100, 90, 45, 1000))['order'], ['B', 'A'])

    def test_cost_per_outcome_uses_the_cheapest_case_and_has_no_limit_without_an_outcome(self):
        result = self.leads('cost-per-outcome', ('A', 100, 80, 20, 1000), ('B', 50, 40, 0, 1500), ('C', 10, 10, 0, 90))
        self.assertEqual([(row['lowest'], row['highest']) for row in result['rows']], [(25, 50), (150, None), (None, None)])
        self.assertEqual((result['rows'][0]['certainly_ahead_of'], result['rows'][0]['order_open_with']), (['B'], ['C']))

    def test_an_unplaced_amount_reverses_an_order_only_when_it_is_large_enough(self):
        rows = [{'id': 's1', 'currency': 'TRY', 'amount': 500}, {'id': 's2', 'currency': 'TRY', 'amount': 350}]
        self.assertEqual(m.order_check({'measure': 'amount', 'rows': rows, 'unplaced': -149})['order'], ['s1', 's2'])
        for unplaced in (-150, 150, -200):
            self.assertIsNone(m.order_check({'measure': 'amount', 'rows': rows, 'unplaced': unplaced})['order'], unplaced)
        unknown = m.order_check({'measure': 'amount', 'rows': [*rows, {'id': 's3', 'currency': 'TRY', 'amount': None}]})
        self.assertEqual((unknown['status'], unknown['rows'][0]['certainly_ahead_of'], unknown['rows'][0]['order_open_with']), ('partly-settled', ['s2'], ['s3']))

    def test_counts_that_cannot_describe_one_population_are_refused(self):
        for row in [('A', 80, 100, 40, 1000), ('A', 100, 80, 90, 1000), ('A', 100, None, 40, 1000)]:
            with self.assertRaises(m.InputError):
                self.leads('outcome-share', row)
        with self.assertRaises(m.InputError):
            self.leads('outcome-share', ('A', 100, 80, 40, 1000), ('A', 100, 80, 20, 1000))
        for request in [{'measure': 'profit'}, {}, {'measure': 'outcome-share', 'unplaced': 5}, {'measure': 'amount', 'rows': [{'id': 'a', 'currency': 'TRY', 'amount': 1}, {'id': 'b', 'currency': 'EUR', 'amount': 1}]}]:
            with self.assertRaises(m.InputError, msg=request):
                m.order_check({'rows': [{'id': 'A', 'currency': 'TRY', 'all': 1, 'linked': 1, 'outcomes': 1}], **request})


class DocumentedRequestTests(unittest.TestCase):
    """The requests printed under "Joining several files" run as printed and give the numbers the text states."""
    def requests(self, slug):
        text = (Path(__file__).resolve().parents[1] / 'skills' / slug / 'references/input-contract.md').read_text(encoding='utf-8')
        section = text.split('## Joining several files\n')[1].split('\n## ')[0]
        return [json.loads(block) for block in re.findall(r'~~~json\n(.*?)~~~', section, re.S)]

    def test_shop_and_crm_files(self):
        [request] = self.requests('orphex-measurement-consistency-check')
        result = m.join(request)
        self.assertEqual([(row['file'], row['matched_rows'], row['rows'], [(line['order_id'], line['revenue']) for line in row['unmatched']]) for row in result['matches']],
                         [('shop.csv', 2, 4, [('o-23', 20), ('o-24', 15)]), ('crm.csv', 2, 3, [('o-25', 10)])])
        self.assertEqual([[line['revenue'] for line in row['unmatched_totals']] for row in result['matches']], [[35], [10]])
        # The cancelled order keeps its own line and its own total.
        self.assertEqual([(line['status'], line['revenue']) for line in result['files'][1]['totals']], [('accepted', 60), ('cancelled', 30)])
        self.assertEqual([(line['order_id'], line['status'], line['revenue']) for line in result['separate']], [('o-21', 'accepted', 50), ('o-22', 'cancelled', 30), ('o-25', 'accepted', 10)])
        dates = [{'name': file['name'], 'one_row_per': ['order_id'], 'counts': [], 'rows': [{'order_id': row['order_id'], 'date': row['date']} for row in file['rows']]} for file in request['files']]
        self.assertEqual(join(*dates, key=['order_id'])['conflicts'], [{'order_id': 'o-21', 'field': 'date', 'values': {'shop.csv': '2026-09-07', 'crm.csv': '2026-09-08'}}])

    def test_shop_and_crm_files_stop_on_a_date_key_or_a_missing_row(self):
        [request] = self.requests('orphex-measurement-consistency-check')
        def stops(key='date', **changes):
            result = m.join({'key': [key], 'files': [{**file, **changes} for file in request['files']]})
            self.assertEqual((result['status'], result['rows']), ('stopped', []))
            return ' '.join(row['reason'] for row in result['stopped_because'])
        self.assertIn('one stated date_basis: {"shop.csv": "order date", "crm.csv": "approval date"}', stops())
        self.assertIn('one stated time_zone: {"shop.csv": null, "crm.csv": null}', stops(time_zone=None, date_basis='order date'))
        self.assertIn('one stated date_basis: {"shop.csv": null, "crm.csv": null}', stops(date_basis=None))
        self.assertIn('not the complete file', stops(key='order_id', row_counts={'read': 5, 'unmatched': 0}))
        shop, crm = request['files']
        self.assertEqual(m.join({'key': ['order_id'], 'files': [{**shop, 'row_counts': {'read': 4, 'unmatched': 0}}, crm]})['status'], 'joined')

    def test_budget_and_spend_files(self):
        [request] = self.requests('orphex-budget-pacing-forecast')
        result = m.join(request)
        self.assertEqual([(row['budget_id'], row['period_budget'], row['spend']) for row in result['rows']], [('b1', 900, 35), ('b7', None, 5)])

    def test_query_and_outcome_files(self):
        [request] = self.requests('orphex-search-term-cleaning')
        result = m.join(request)
        self.assertEqual([(row['query'], row['spend'], row['conversions']) for row in result['rows']], [('team planner', 40, 3), ('planner poster', 12, None)])

    def test_sales_cost_and_ad_files(self):
        [request] = self.requests('orphex-product-profitability-review')
        result = m.join(request)
        self.assertEqual((result['files'][2]['totals'][0]['ad_spend'], result['files'][2]['rows_without_id'][0]['ad_spend']), (125, 25))
        ledger = m.profitability({'products': result['rows'], 'source_totals': {'ad_spend': 125}})
        self.assertEqual((ledger['products'][0]['contribution_after_ads'], ledger['source_check']['ad_spend']['unallocated']), (110, 25))

    def test_ads_and_crm_files(self):
        slug = 'orphex-lead-quality-crm-feedback-review'
        joining, ordering = self.requests(slug)
        folder = Path(__file__).resolve().parents[1] / 'skills' / slug
        printed = re.findall(r'~~~csv\n(.*?)~~~', (folder / 'references/input-contract.md').read_text(encoding='utf-8'), re.S)
        example = list(csv.DictReader((folder / 'assets/example-input.csv').read_text(encoding='utf-8').splitlines()))
        for file, block in zip(joining['files'], printed, strict=True):
            self.assertEqual([{key: str(value) for key, value in row.items()} for row in file['rows']], list(csv.DictReader(block.splitlines())))
        stages = {'matched': 'matched_leads', 'qualified': 'qualified_leads', 'won': 'won_customers'}
        result = m.join(joining)
        self.assertEqual([(row['campaign_id'], row['spend'], row['platform_leads']) for row in result['rows']],
                         [(row['campaign_id'], int(row['spend']), int(row['platform_leads'])) for row in example])
        self.assertEqual([(row['campaign_id'], row['stage'], row['leads']) for row in result['separate']],
                         [(row['campaign_id'], stage, int(row[column])) for row in example for stage, column in stages.items()])
        checked = m.order_check(ordering)
        self.assertEqual([(row['lowest'], row['highest']) for row in checked['rows']], [(1000 / 28, 1000 / 8), (1000 / 14, 1000 / 9)])
        self.assertEqual((checked['status'], checked['order']), ('open', None))

    def test_the_example_states_each_turning_point(self):
        folder = Path(__file__).resolve().parents[1] / 'skills/orphex-lead-quality-crm-feedback-review'
        c1, c2 = ({key: int(value) for key, value in row.items() if value.isdigit()}
                  for row in csv.DictReader((folder / 'assets/example-input.csv').read_text(encoding='utf-8').splitlines()))
        rate = lambda column, row, more=0: Fraction(row[column] + more, row['platform_leads'])
        price = lambda column, row, more=0: Fraction(row[column] + more, row['spend'])  # outcomes per unit spent: higher is cheaper
        measures = {'Qualified / all origin leads': (rate, 'qualified_leads'), 'Cost / qualified': (price, 'qualified_leads'),
                    'Won / all origin leads': (rate, 'won_customers'), 'Cost / won': (price, 'won_customers')}
        output = (folder / 'references/example-output.md').read_text(encoding='utf-8')
        for label, (score, column) in measures.items():
            needed = next(k for k in range(1, 1000) if score(column, c1, k) > score(column, c2))
            [line] = [line for line in output.splitlines() if line.startswith(f'| {label} |') and line.count('|') == 6]
            self.assertRegex(line.split('|')[5].strip(), rf'^{needed}\b', label)
        self.assertIn('No budget transfer is proposed', output)


if __name__ == '__main__':
    unittest.main()
