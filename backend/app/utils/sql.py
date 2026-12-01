def like_pattern(term: str) -> str:
    """Treat %, _ and backslash typed by a user as ordinary characters. Use with escape='\\\\'."""
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"
