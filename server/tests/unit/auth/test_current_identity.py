from app.modules.users.services.identity import current_identity
from tests.support.factories import make_user


def test_current_identity_exposes_sorted_active_role_codes():
    identity = current_identity(
        make_user(),
        None,
        {"reports.read"},
        {"CLUSTER_COORDINATOR", "ADMIN"},
    )

    assert identity.permissions == ["reports.read"]
    assert identity.role_codes == ["ADMIN", "CLUSTER_COORDINATOR"]
