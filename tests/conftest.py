# Shared by every test (Week 17 S2, ADR-018): an app registers its store as a source of kill switches; forget it after
# each test, so a switch turned on in one test's store never reaches another test.
import pytest
from precheck import killswitch

@pytest.fixture(autouse=True)
def _no_service_switches_left_over():
    yield
    killswitch.use(None)
