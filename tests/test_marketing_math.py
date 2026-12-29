import importlib.util
import unittest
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


if __name__ == '__main__':
    unittest.main()
