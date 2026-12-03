"""Compare two published-year work calendars with compensation and tax rules fixed."""
import math
from etl.offer_lab import catalog, evaluate


def compare(calculate, team_id, residence, salary, comparison_team_id=None, year=None, residence_mode="same", schedule_mode="actual", template="a"):
    team = next((t for t in catalog()['teams']['NFL'] if t['id'] == team_id), None)
    if not team:
        raise ValueError('Choose an NFL team.')
    if residence_mode not in ("same", "team"):
        raise ValueError("Choose team-based or same residence.")
    if residence_mode == "same" and residence not in {s['code'] for s in catalog()['states']}:
        raise ValueError('Choose a U.S. residence.')
    if isinstance(salary, bool) or not isinstance(salary, (int, float)) or not math.isfinite(salary) or not 0 < salary <= 1_000_000_000:
        raise ValueError('Salary must be positive and no more than $1 billion.')
    comparison_team = team if comparison_team_id is None else next((t for t in catalog()['teams']['NFL'] if t['id'] == comparison_team_id), None)
    if not comparison_team:
        raise ValueError('Choose a comparison NFL team.')
    if year is not None and (type(year) is not int or year not in (2025, 2026)):
        raise ValueError('Choose 2025 or 2026.')
    if schedule_mode not in ('actual', 'shared') or template not in ('a', 'b'):
        raise ValueError('Choose a supported schedule mode and template.')
    shared = None
    away_games = []
    if schedule_mode == 'shared':
        if year is None:
            raise ValueError('Choose a common calendar year for shared away games.')
        template_team = team if template == 'a' else comparison_team
        shared, away_games = shared_calendars([team['id'], comparison_team['id']], template_team['id'], year)
    results = []
    for selected_team, selected_year in ((team, year or 2025), (comparison_team, year or 2026)):
        offer = dict(team=selected_team, residence=selected_team['base_state'] if residence_mode == "team" else residence, salaries=[salary])
        config = dict(league='NFL', start=selected_year, role='position', travel=1, filing='single')
        results.append(evaluate_shared(calculate, selected_team, offer['residence'], salary, selected_year, shared[len(results)]) if shared is not None else evaluate(calculate, config, offer))
    return dict(results=results, difference=results[1]['remaining']-results[0]['remaining'], tax_year=2026, residence_mode=residence_mode, schedule_mode=schedule_mode, template=template, away_games=away_games)


def shared_calendars(team_ids, template_id, year):
    """Synthetic equal-day regular-season calendars using one team's fixture dates."""
    from datetime import date, timedelta
    from etl.league_projection import season_variants
    from etl.estimated_duty_days import teams
    games = season_variants(template_id.removeprefix('NFL_'), year)[0]
    if not games:
        raise ValueError('No published regular-season template is available.')
    first = min(date.fromisoformat(g['date']) for g in games) - timedelta(days=1)
    last = max(date.fromisoformat(g['date']) for g in games)
    calendars = []
    for team_id in team_ids:
        info = teams()[team_id]
        rows = {}
        day = first
        while day <= last:
            if day.weekday() != 1:
                rows[day.isoformat()] = dict(date=day.isoformat(), state=info['practice_state'], locality=info['practice_locality'] or None, shared_away=False)
            day += timedelta(days=1)
        for game in games:
            match = date.fromisoformat(game['date'])
            for lag in range(1 if game['home'] else 2):
                key = (match-timedelta(days=lag)).isoformat()
                state = info['stadium_state'] if game['home'] else game['state']
                locality = (info['stadium_locality'] or None) if game['home'] else game.get('locality')
                if state == 'MD':
                    locality = 'MDNR'
                rows[key] = dict(date=key, state=state, locality=locality, shared_away=not game['home'])
        calendars.append([rows[key] for key in sorted(rows)])
    return calendars, [dict(date=g['date'], opponent=g['opponent'], state=g['state'], city=g.get('city', '')) for g in games if not g['home']]


def evaluate_shared(calculate, team, residence, salary, year, rows):
    from collections import Counter
    from etl.offer_lab import inputs_for
    from etl.estimated_duty_days import STATES
    result = calculate(inputs_for(rows, salary, residence, 'single'))
    amounts = dict(federal=result['national']['federal'], payroll=result['national']['payroll']['total'], state=result['tax']['total'], local=result['local']['total'], total_tax=result['total_tax'], remaining=result['remaining'])
    days = dict(Counter(r['state'] for r in rows if r['state']))
    annual = dict(year=year, cash=salary, **amounts, duty_days=len(rows), foreign_days=sum(not r['state'] for r in rows), state_days=days, tax_year=2026)
    return dict(team=team, residence=residence, residence_name=STATES[residence], annual=[annual], gross=salary, **amounts, take_home_percentage=amounts['remaining']/salary*100, sources=result['sources'])
