from importlib.metadata import distribution

import reporting_system_inference


def test_distribution_includes_importable_package() -> None:
    package = distribution("reporting-system-inference")

    assert package.metadata["Name"] == "reporting-system-inference"
    assert reporting_system_inference.__spec__ is not None
