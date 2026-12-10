import pytest

pytest_plugins = "pytest_homeassistant_custom_component"


@pytest.fixture(autouse=True)
def _reset_types():
    yield
    from custom_components.skyrc_mc3000 import rules

    rules.set_models(rules.DEFAULT_TYPES)
