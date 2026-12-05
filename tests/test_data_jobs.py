import pytest
from structurebreak_api.data_jobs import _month_pairs


def test_month_pairs_crosses_year() -> None:
    assert _month_pairs("2024-11", "2025-02") == [
        (2024, 11),
        (2024, 12),
        (2025, 1),
        (2025, 2),
    ]


def test_month_pairs_rejects_reverse_range() -> None:
    with pytest.raises(ValueError):
        _month_pairs("2025-02", "2024-11")
