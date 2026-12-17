"""Supported Bhutan location hierarchy shared by validation, seeding and reads.

Rural addresses use Dzongkhag -> Gewog -> Chiwog. Self-governing urban
municipalities use Dzongkhag -> Thromde -> Thromde Tshogpa Demkhong. A Thromde
is the urban counterpart of a Gewog and a Demkhong the counterpart of a Chiwog,
so each pair shares a level.
"""

BHUTAN_TYPE_CODES = frozenset({"DZONGKHAG", "GEWOG", "CHIWOG", "THROMDE", "DEMKHONG"})
BHUTAN_PARENT_RULES = frozenset(
    {
        ("DZONGKHAG", "GEWOG"),
        ("GEWOG", "CHIWOG"),
        ("DZONGKHAG", "THROMDE"),
        ("THROMDE", "DEMKHONG"),
    }
)
# Second-level jurisdictions and their subdivisions.
BHUTAN_JURISDICTION_CODES = ("GEWOG", "THROMDE")
BHUTAN_SUBDIVISION_CODES = ("CHIWOG", "DEMKHONG")

UNSUPPORTED_TYPE_MESSAGE = (
    "Bhutan supports only Dzongkhag, Gewog, Chiwog, Thromde and Demkhong locations"
)
HIERARCHY_MESSAGE = (
    "Bhutan hierarchy must be Dzongkhag -> Gewog -> Chiwog "
    "or Dzongkhag -> Thromde -> Demkhong"
)
