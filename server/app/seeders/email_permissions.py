EMAIL_PERMISSIONS = {
    "emails.read": (
        "Read email delivery queue",
        "Inspect email delivery metadata and queue statistics; bodies and tokens are excluded.",
    ),
    "emails.manage": (
        "Manage email delivery queue",
        "Retry failed jobs and cancel queued jobs; does not permit arbitrary recipient sending.",
    ),
}
