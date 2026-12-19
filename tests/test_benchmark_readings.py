import pytest

from benchmarks.readings import check_ratio, load, readings


def test_checkout_interprets_readings_without_a_package_context() -> None:
    interpret = load()

    check_ratio(1 / 7, (1, 7), interpret(1 / 7))


def test_readings_are_reproducible_with_a_second_uniform_sample() -> None:
    samples = readings(128)

    assert samples == readings(128)
    assert {len(values) for values in samples.values()} == {128}
    assert samples["varied"] != samples["fresh"]
    assert all(-100 <= x <= 100 for x in samples["fresh"])


@pytest.mark.parametrize("name, denominator", [("tenths", 10), ("sevenths", 7)])
def test_fractional_readings(name: str, denominator: int) -> None:
    values = readings(128)[name]

    assert all(round(x * denominator) / denominator == x for x in values)
    assert any(x != int(x) for x in values)


def test_equal_fractions_can_have_different_denominators() -> None:
    check_ratio(0.5, (1, 2), (5, 10))


@pytest.mark.parametrize("ratio", [(0, 0), (2**54 + 1, 2**55)])
def test_invalid_or_changed_fraction_fails_even_if_the_float_matches(
    ratio: tuple[int, int],
) -> None:
    with pytest.raises(ValueError, match="0.5"):
        check_ratio(0.5, (1, 2), ratio)
