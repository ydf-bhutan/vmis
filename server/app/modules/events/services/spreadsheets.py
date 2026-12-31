def display_enum(value: str) -> str:
    return value.replace("_", " ").title()


def spreadsheet_safe(value: str) -> str:
    return f"\t{value}" if value.lstrip().startswith(("=", "+", "-", "@")) else value
