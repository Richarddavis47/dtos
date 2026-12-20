"""League-specific conversion of projected football statistics."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_FLOOR, ROUND_HALF_UP
from math import isfinite
from typing import Any, NamedTuple


SCORING_METHOD_VERSION = "sleeper-coefficient-4dp-decimal-v3"
DISPLAY_METHOD_VERSION = "sleeper-web-sequential-number-tofixed2-qualified-v3"


def scoring_coefficient(value: Any) -> Decimal:
    """Sleeper calcFn normalizes weights with Math.round(weight * 10000).

    Use exact decimals and JS's ties-toward-positive-infinity rule. This is
    coefficient normalization, NOT projection/stat rounding. Preserve source
    coefficients in provenance; do not rewrite league settings.
    """
    scaled = Decimal(str(value or 0)) * 10000
    return (scaled + Decimal('.5')).to_integral_value(rounding=ROUND_FLOOR) / 10000


STAT_KEYS = {
    "pass_yd": "pass_yd", "pass_td": "pass_td", "pass_int": "pass_int",
    "pass_2pt": "pass_2pt", "rush_yd": "rush_yd", "rush_td": "rush_td",
    "rush_2pt": "rush_2pt", "rec": "rec", "rec_yd": "rec_yd",
    "rec_td": "rec_td", "rec_2pt": "rec_2pt", "fum_lost": "fum_lost",
    "fgm": "fgm", "fgmiss": "fgmiss", "xpm": "xpm", "xpmiss": "xpmiss",
}
STAT_KEYS.update({key: key for key in (
    'pass_att', 'pass_cmp', 'pass_inc', 'pass_cmp_40p', 'pass_fd', 'pass_sack',
    'pass_td_40p', 'pass_td_50p', 'pass_int_td', 'rush_att', 'rush_fd', 'rush_40p',
    'rush_td_40p', 'rush_td_50p', 'rec_fd', 'rec_40p', 'rec_td_40p', 'rec_td_50p',
    'rec_0_4', 'rec_5_9', 'rec_10_19', 'rec_20_29', 'rec_30_39', 'fum',
    'bonus_rec_te', 'bonus_rec_rb', 'bonus_rec_wr', 'bonus_rush_td_qb',
    'bonus_pass_yd_300', 'bonus_pass_yd_400', 'bonus_rush_yd_100', 'bonus_rec_yd_100',
    'fgm_0_19', 'fgm_20_29', 'fgm_30_39', 'fgm_40_49', 'fgm_50p',
)})

# Score only explicit source statistics with the league's own coefficients.
# Never derive points/yardage buckets from a projected mean or use pts_ppr
# as a substitute for the configured league's defensive scoring.
STAT_KEYS.update({key: key for key in (
    'sack', 'int', 'ff', 'fum_rec', 'fum_rec_td', 'safe', 'blk_kick',
    'def_td', 'def_st_td', 'def_st_ff', 'def_st_fum_rec',
    'st_td', 'st_ff', 'st_fum_rec', 'def_kr_yd', 'def_pr_yd', 'tkl_loss',
    'pts_allow', 'pts_allow_0', 'pts_allow_1_6', 'pts_allow_7_13',
    'pts_allow_14_20', 'pts_allow_21_27', 'pts_allow_28_34', 'pts_allow_35p',
    'yds_allow', 'yds_allow_0_100', 'yds_allow_100_199', 'yds_allow_200_299',
    'yds_allow_300_349', 'yds_allow_350_399', 'yds_allow_400_449',
    'yds_allow_450_499', 'yds_allow_500_549', 'yds_allow_550p',
)})


# Sleeper distinguishes Special Teams Player, Special Teams Defense and IDP.
# In particular, an offensive record can contain def_kr_yd. It is not kr_yd.
STAT_KEYS.update({key: key for key in (
    'kr_yd', 'pr_yd', 'fga', 'fgm_yds', 'fgm_50_59', 'fgm_60p',
    'fgmiss_0_19', 'fgmiss_20_29', 'fgmiss_30_39', 'fgmiss_40_49', 'fgmiss_50p',
    'idp_ff', 'idp_fum_rec', 'idp_int', 'idp_int_ret_yd', 'idp_pass_def',
    'idp_tkl', 'idp_tkl_ast', 'idp_tkl_loss', 'idp_tkl_solo', 'idp_sack',
)})
_TEAM = frozenset({'sack', 'int', 'ff', 'fum_rec', 'safe', 'blk_kick', 'tkl_loss'}) | frozenset(
    key for key in STAT_KEYS if key.startswith(('def_', 'pts_allow', 'yds_allow')))
_BONUS = {'bonus_rec_te': ('TE', 'rec'), 'bonus_rec_wr': ('WR', 'rec'),
          'bonus_rec_rb': ('RB', 'rec'), 'bonus_rush_td_qb': ('QB', 'rush_td')}
_FIRST = {'pass_fd': 'pass_cmp', 'rec_fd': 'rec', 'rush_fd': 'rush_att'}
_POSITION_FIRST = {'bonus_fd_' + p.lower(): p for p in ('QB', 'RB', 'WR', 'TE')}
STAT_KEYS.update({key: key for key in _POSITION_FIRST})
_MISSES = ('fgmiss_0_19', 'fgmiss_20_29', 'fgmiss_30_39', 'fgmiss_40_49', 'fgmiss_50p')
_IDP = frozenset(('DL', 'DE', 'DT', 'DB', 'CB', 'LB', 'OLB', 'ILB', 'S', 'FS', 'SS', 'IDP'))
_DEFENSE = frozenset(('DEF', 'DST', 'D/ST'))
FIRST_DOWN_NOTE = ('Sleeper’s first-down estimates can exceed the plays that count. '
                   'They affect projected points in this league. Treat close calls as uncertain.')


def first_down_notice(scoring: dict[str, Any]) -> str | None:
    try:
        if any(key in scoring and _weight(scoring, key) for key in (*_FIRST, *_POSITION_FIRST)):
            return FIRST_DOWN_NOTE
    except (TypeError, InvalidOperation, OverflowError, ValueError):
        return 'Check your league’s first-down scoring settings before comparing projections.'
    return None


class ProjectionScore(NamedTuple):
    value: float | None
    reason: str | None = None
    conditional: bool = False
    subtotal: float | None = None


def _applies(key: str, position: str) -> bool:
    if key in _TEAM:
        return position in _DEFENSE
    if position in _DEFENSE:
        return False
    if key in _POSITION_FIRST:
        return position == _POSITION_FIRST[key]
    if key in _BONUS:
        return position == _BONUS[key][0]
    if key.startswith('idp_'):
        return position in _IDP
    if key.startswith(('fg', 'xp')):
        return position in {'K', 'PK'}
    if key in {'pr_yd', 'kr_yd'} or key.startswith('st_'):
        return bool(position)
    return True


def _weight(scoring, key):
    weight = scoring[key]
    if isinstance(weight, bool) or weight is None or not isfinite(float(weight)):
        raise ValueError('Invalid scoring weight')
    return scoring_coefficient(weight)


def score_projection(stats: dict[str, Any], scoring: dict[str, Any], position: str = '') -> ProjectionScore:
    """Qualify a player-week by contributing observations, never by its sum."""
    position = position.upper()
    total = Decimal(0)
    observed = False
    conditional = False
    missing_first = False
    try:
        for key, raw in stats.items():
            if key not in STAT_KEYS or key not in scoring or not _applies(key, position):
                continue
            weight = _weight(scoring, key)
            if not weight:
                # A matching observation in an explicitly all-zero scoring
                # profile proves a zero. One disabled category in a league
                # with other scoring rules cannot qualify an empty subtotal.
                if observed or any(_weight(scoring, rule) for rule in scoring):
                    continue
            if isinstance(raw, bool) or not isfinite(float(raw)):
                raise ValueError('Invalid projected statistic')
            observed = True
            total += Decimal(str(raw)) * weight
            conditional |= bool(weight) and (key in _FIRST or key in _POSITION_FIRST)
        # These are linear position rules. An explicit bonus, even zero, wins.
        # Never derive an event probability or a yardage bucket from a mean.
        for key, (role, base) in _BONUS.items():
            if position != role or key in stats or base not in stats:
                continue
            name = 'rec_te' if key == 'bonus_rec_te' and key not in scoring else key
            if name in scoring and (weight := _weight(scoring, name)):
                if isinstance(stats[base], bool) or not isfinite(float(stats[base])):
                    raise ValueError('Invalid position evidence')
                observed = True
                total += Decimal(str(stats[base])) * weight
        # Sleeper defines missed kicks as the sum of five disjoint bands
        # when no aggregate is supplied. Do not infer misses from FGA - FGM.
        if position in {'K', 'PK'} and 'fgmiss' in scoring and 'fgmiss' not in stats:
            weight = _weight(scoring, 'fgmiss')
            for band in _MISSES:
                if weight and band in stats:
                    if isinstance(stats[band], bool) or not isfinite(float(stats[band])):
                        raise ValueError('Invalid missed kicks')
                    observed = True
                    total += weight * Decimal(str(stats[band]))
        extra = 'bonus_fd_' + position.lower()
        bonus = (_weight(scoring, extra) if extra in _POSITION_FIRST and extra in scoring
                 and extra not in stats else Decimal(0))
        for key, opportunities in _FIRST.items():
            if bonus and key in stats:
                if isinstance(stats[key], bool) or not isfinite(float(stats[key])):
                    raise ValueError('Invalid first downs')
                total += bonus * Decimal(str(stats[key]))
                observed = conditional = True
            if (key not in stats and position not in _DEFENSE
                    and (bonus or (key in scoring and _weight(scoring, key))) and (float(stats.get(opportunities, 0)) > 0
                    or float(stats.get(key.split('_')[0] + '_yd', 0)) > 0)):
                missing_first = True
        if not isfinite(float(total)):
            raise ValueError('Nonfinite projection')
    except (ValueError, TypeError, OverflowError, InvalidOperation):
        return ProjectionScore(None, 'UNSUPPORTED_SCORING')
    if missing_first:
        return ProjectionScore(None, 'MISSING_FIRST_DOWNS', subtotal=float(total) if observed else None)
    if not observed:
        reason = 'UNSUPPORTED_SCORING' if stats.keys() & STAT_KEYS.keys() else 'NO_SCORING_STATISTICS'
        return ProjectionScore(None, reason)
    return ProjectionScore(float(total), conditional=conditional)


def fantasy_points(stats: dict[str, Any], scoring: dict[str, Any], position: str = "") -> float | None:
    return score_projection(stats, scoring, position).value


def sleeper_web_display(stats: dict[str, Any], scoring: dict[str, Any],
                        source_stat_order: list[str] | None, position: str = "") -> str | None:
    """Replay only the proven web display rule, never an optimization input.

    Public Sleeper code iterates Object.keys(stats), adds binary64 calcFn
    contributions sequentially, and calls Number.toFixed(2). Canonical decimal
    totals deliberately do not inherit those binary rounding artifacts.
    Older evidence without source order cannot prove exact web display parity.
    """
    if (source_stat_order is None or len(source_stat_order) != len(set(source_stat_order))
            or set(source_stat_order) != set(stats)
            or len(source_stat_order) != len(stats)
            or score_projection(stats, scoring, position).value is None):
        return None
    # Direct projected kick yards and constructed totals need not match
    # the website's estimated distance bands or iteration order.
    extra = 'bonus_fd_' + position.lower()
    if ((position.upper() in {'K', 'PK'} and (scoring.get('fgm_yds') or
            (scoring.get('fgmiss') and 'fgmiss' not in stats and any(k in stats for k in _MISSES))))
            or (scoring.get(extra) and extra not in stats)):
        return None
    # Synthesized position bonuses have no proven source ordering.
    for key, (role, base) in _BONUS.items():
        if position.upper() == role and base in stats and key not in stats and (
                scoring.get(key) or (key == 'bonus_rec_te' and scoring.get('rec_te'))):
            return None
    total = 0.0
    for key in source_stat_order:
        if key in STAT_KEYS and key in scoring and _applies(key, position.upper()):
            total += float(scoring_coefficient(scoring[key])) * float(stats[key])
    # ECMA toFixed chooses the nearest decimal to the exact binary value, with
    # ties away from zero. Decimal(str(total)) would erase the binary boundary.
    return format(Decimal.from_float(total).quantize(Decimal('.01'), rounding=ROUND_HALF_UP), '.2f')
