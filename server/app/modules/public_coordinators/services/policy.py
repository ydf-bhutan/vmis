from fastapi import HTTPException

READ = "coordinators.assignments.read"
MANAGE = "coordinators.assignments.manage"


def check_version(actual: int, expected: int) -> None:
    if actual != expected:
        raise HTTPException(409, "Profile changed. Reload it before continuing.")


def check_transition(
    status: str,
    action: str,
    introduction: str,
    portrait: bool,
    feedback: str | None = None,
) -> None:
    if action == "submit":
        if status == "PENDING":
            raise HTTPException(409, "This revision is already awaiting review")
        if not introduction.strip() or not portrait:
            raise HTTPException(422, "A public portrait and introduction are required")
    elif action in {"publish", "request-changes", "reject"}:
        if status != "PENDING":
            raise HTTPException(409, "Only a submitted revision can be reviewed")
        if action == "publish" and (not introduction.strip() or not portrait):
            raise HTTPException(422, "A public portrait and introduction are required")
        if action != "publish" and len((feedback or "").strip()) < 3:
            raise HTTPException(422, "Provide feedback of at least three characters")
