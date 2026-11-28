def payload(**values):
    return {
        "name": "Bronze Volunteer",
        "description": None,
        "eligible_user_type": "VOLUNTEER",
        "measurement_type": "VERIFIED_VOLUNTEER_HOURS",
        "threshold_value": "100",
        "award_method": "AUTOMATIC",
        "effective_at": "2026-10-08T10:00:00+06:00",
        **values,
    }
