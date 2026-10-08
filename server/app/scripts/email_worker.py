"""Compatibility command for Celery notification/email workers."""

from app.scripts.notification_worker import main

if __name__ == "__main__":
    main()
