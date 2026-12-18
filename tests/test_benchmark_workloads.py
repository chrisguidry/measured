from benchmarks.workloads import workloads


def test_native_and_measured_validate_the_same_operations() -> None:
    native = workloads("native")
    measured = workloads("measured")

    assert native
    assert measured.keys() == native.keys()
