"""Default grants for evidence-backed programme records."""

PORTFOLIO_RECORD_PERMISSIONS = {
    "portfolio_records.settings.read": (
        "View skill and achievement verification settings",
        "Read verification requirements and reviewer routing.",
    ),
    "portfolio_records.settings.update": (
        "Manage skill and achievement verification settings",
        "Change verification requirements and reviewer routing for future submissions.",
    ),
    "portfolio_records.read_all": (
        "View all skills and achievements",
        "Read private skill and achievement submissions.",
    ),
    "portfolio_records.review_all": (
        "Review all skills and achievements",
        "Review any other user's submissions, including coordinators.",
    ),
    "portfolio_records.read_scoped": (
        "View scoped skills and achievements",
        "Read submissions within current coordinator assignments.",
    ),
    "portfolio_records.review_scoped": (
        "Review scoped skills and achievements",
        "Review volunteer submissions within current coordinator assignments.",
    ),
    "achievement_categories.manage": (
        "Manage achievement categories",
        "Manage categories, availability and per-user achievement limits.",
    ),
}
