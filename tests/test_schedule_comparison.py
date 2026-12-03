import unittest
from dashboard.server import calculate
from etl.schedule_comparison import compare


class ScheduleComparison(unittest.TestCase):
    def test_only_work_calendar_changes(self):
        out = compare(calculate, 'NFL_BUF', 'FL', 10_000_000)
        a, b = out['results']
        self.assertEqual([a['annual'][0]['year'], b['annual'][0]['year']], [2025, 2026])
        for key in ('gross', 'residence', 'federal', 'payroll'):
            self.assertEqual(a[key], b[key])
        for result in (a, b):
            self.assertEqual(result['annual'][0]['tax_year'], 2026)
            self.assertAlmostEqual(result['remaining'] + result['total_tax'], result['gross'])
            row = result['annual'][0]
            self.assertAlmostEqual(sum(row['state_days'].values()) + row['foreign_days'], row['duty_days'])
        self.assertAlmostEqual(out['difference'], b['remaining'] - a['remaining'])

    def test_invalid_inputs(self):
        for team, residence, salary in [('bad', 'NY', 1), ('NFL_BUF', 'bad', 1), ('NFL_BUF', 'NY', float('nan')), ('NFL_BUF', 'NY', 0)]:
            with self.assertRaises(ValueError):
                compare(calculate, team, residence, salary)

    def test_shared_away_dates_and_equal_duty_days(self):
        from etl.schedule_comparison import shared_calendars
        for template in ('NFL_BUF', 'NFL_MIA'):
            calendars, games = shared_calendars(['NFL_BUF', 'NFL_MIA'], template, 2025)
            a, b = calendars
            self.assertTrue(games)
            self.assertEqual([r['date'] for r in a], [r['date'] for r in b])
            road = lambda rows: [(r['date'], r['state'], r['locality']) for r in rows if r['shared_away']]
            self.assertEqual(road(a), road(b))
            self.assertTrue(road(a))
            self.assertEqual({r['state'] for r in a if not r['shared_away']}, {'NY'})
            self.assertEqual({r['state'] for r in b if not r['shared_away']}, {'FL'})
        out = compare(calculate, 'NFL_BUF', 'NY', 10_000_000, 'NFL_MIA', 2025, 'team', 'shared', 'a')
        a, b = out['results']
        self.assertEqual(a['annual'][0]['duty_days'], b['annual'][0]['duty_days'])
        self.assertEqual(a['gross'], b['gross'])
        self.assertEqual(a['federal'], b['federal'])
        self.assertEqual([a['residence'], b['residence']], ['NY', 'FL'])

    def test_identical_team_and_shared_residence_has_no_difference(self):
        out = compare(calculate, 'NFL_BUF', 'TX', 10_000_000, 'NFL_BUF', 2026, 'same', 'shared', 'b')
        self.assertEqual(out['difference'], 0)
