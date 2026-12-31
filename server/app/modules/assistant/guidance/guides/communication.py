"""Announcements, resources, testimonials and feedback."""

from app.modules.assistant.guidance.guides.guide import Guide

GUIDES = (
    Guide(
        "communication.announcements",
        "Read announcements or publish an update",
        "Open Announcements to read published updates visible to you. If you can create "
        "announcements, choose New announcement, write the content and choose the audience "
        "and other available settings. Save as a draft or publish if your account has "
        "publishing access.",
        "communication.announcements",
    ),
    Guide(
        "communication.notifications",
        "Read notifications and set preferences",
        "Open the bell menu or Notifications to read updates and open linked records. Use "
        "the available read actions to clear unread indicators. Use notification "
        "preferences where available to control supported channels and notification "
        "categories.",
        "communication.notifications",
    ),
    Guide(
        "resources.browse",
        "Browse and download resources",
        "Open Resource Library. Search or filter by category, open a resource and use its "
        "download or external link. Visitors can use the public Resources page to find "
        "resources that are active and marked public.",
        "resources.browse",
    ),
    Guide(
        "resources.manage",
        "Add, update or archive resources",
        "Open Resource Library and use the management actions available to you. Choose a "
        "category, enter the resource details and attach a file or add an external link. "
        "Set the visibility and status before saving. Active public resources can appear on "
        "the public site.",
        "resources.browse",
        any_permissions=("resources.create", "resources.update", "resources.archive"),
    ),
    Guide(
        "testimonials.owner",
        "Submit or withdraw a testimonial",
        "Open Testimonials to see your submissions. Use the available creation action to "
        "share a story, then check its review and publication status. Use Withdraw for an "
        "eligible submission you no longer want published or considered.",
        "testimonials.owner",
        permissions=("testimonials.read_own",),
    ),
    Guide(
        "testimonials.review",
        "Review and publish testimonials",
        "Open Testimonials and filter the review list by status. Review the story and "
        "author consent details. Use the available actions to approve, reject, publish or "
        "withdraw as appropriate. Only eligible published stories appear publicly.",
        "testimonials.review",
        permissions=("testimonials.read_all",),
    ),
    Guide(
        "feedback.submit",
        "Send overall feedback about VMIS",
        "Open Feedback and fill in the currently published form. Answer required questions "
        "and submit. Reopen Feedback to see your own submission history. Event-specific "
        "feedback is completed from My Participation after eligible attendance.",
        "feedback.submit",
        permissions=("feedback.submit",),
    ),
    Guide(
        "feedback.review",
        "Analyze and export overall VMIS feedback",
        "Open Feedback and use Summary for aggregate results, Question for answers grouped "
        "by question, or Individual to inspect submissions. Apply the available filters. "
        "Use the export action if your account has export access.",
        "feedback.submit",
        permissions=("feedback.view",),
    ),
    Guide(
        "feedback.settings",
        "Edit and publish the overall feedback form",
        "Open Feedback Settings. Edit the draft form, choose question types and required "
        "answers, then publish when ready. Published versions preserve the questions "
        "associated with earlier submissions.",
        "feedback.settings",
        permissions=("feedback.settings.manage",),
    ),
)
