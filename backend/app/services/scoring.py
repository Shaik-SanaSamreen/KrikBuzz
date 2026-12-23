from dataclasses import dataclass

from app.models.innings import Innings

ORDERED_BUCKETS: tuple[str, ...] = ("0-5", "6-10", "11+")


@dataclass(frozen=True)
class DeliveryOutcome:
    """Structured outcome of a single cricket delivery."""

    batsman_runs: int
    extra_runs: int
    total_runs: int
    wicket: bool
    wicket_type: str | None
    is_legal: bool
    commentary: str


def format_overs(legal_balls: int) -> str:
    """Format legal balls into cricket overs notation (e.g. 7 -> '1.1')."""
    if legal_balls < 0:
        raise ValueError("legal_balls must be non-negative")
    return f"{legal_balls // 6}.{legal_balls % 6}"


def calculate_run_rate(total_runs: int, legal_balls: int) -> float:
    """Compute current run rate (runs per 6 legal balls)."""
    if legal_balls <= 0:
        return 0.0
    return round((total_runs * 6) / legal_balls, 2)


def apply_delivery(
    innings: Innings,
    outcome: DeliveryOutcome,
    *,
    max_overs: int = 20,
) -> tuple[int, int, bool]:
    """
    Apply a delivery to an Innings instance in-place.

    Returns (over_number, ball_number, innings_completed).
    Legal balls advance the over/ball count; wides/no-balls do not.
    """
    over_number = (innings.legal_balls // 6) + 1
    ball_number = (innings.legal_balls % 6) + 1

    innings.total_runs += outcome.total_runs
    innings.extras += outcome.extra_runs
    if outcome.is_legal:
        innings.legal_balls += 1
    if outcome.wicket and innings.wickets < 10:
        innings.wickets += 1

    innings_completed = innings.wickets >= 10 or innings.legal_balls >= max_overs * 6
    return over_number, ball_number, innings_completed


def bucket_for_over_runs(runs: int) -> str:
    """Map total runs scored in an over to its prediction bucket."""
    if runs <= 5:
        return "0-5"
    if runs <= 10:
        return "6-10"
    return "11+"


def score_prediction(predicted_bucket: str, actual_bucket: str) -> int:
    """
    Score a prediction against the actual over bucket:
    - 10 points for exact match
    - 3 points for adjacent bucket in ['0-5', '6-10', '11+']
    - 0 points otherwise
    """
    if predicted_bucket not in ORDERED_BUCKETS or actual_bucket not in ORDERED_BUCKETS:
        raise ValueError("Invalid prediction bucket.")
    diff = abs(ORDERED_BUCKETS.index(predicted_bucket) - ORDERED_BUCKETS.index(actual_bucket))
    if diff == 0:
        return 10
    if diff == 1:
        return 3
    return 0
