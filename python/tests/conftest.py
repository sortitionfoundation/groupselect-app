import pytest
from hypothesis import HealthCheck, settings

from base_app.testing.harness import Harness
from golden_util import fixture_project
from groupselect_engine.api import make_context, registry

settings.register_profile(
    "default", deadline=None, suppress_health_check=[HealthCheck.too_slow]
)
settings.load_profile("default")


@pytest.fixture
def project():
    return fixture_project()


@pytest.fixture
def app():
    """A harness over a fresh engine, no project open."""
    return Harness(registry, make_context())


@pytest.fixture
def new_app(app):
    """A harness with an empty project open."""
    app.call("project.new")
    return app


@pytest.fixture
def loaded(app, project):
    """A harness over the fixture project the goldens were recorded from."""
    app.ctx.projects._project = project
    return app
