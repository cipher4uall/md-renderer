#!/usr/bin/env python3
"""Build icon_index.json by scanning the icons directory and adding metadata."""

import json
from pathlib import Path

ICON_DIR = Path(__file__).parent.resolve()
INDEX_PATH = ICON_DIR / "icon_index.json"

# Metadata for each icon: description and search tags
# Organized by category
METADATA = {
    "infrastructure": {
        "server": ("Server hardware unit", ["hardware", "host", "machine", "compute"]),
        "server-cog": ("Server with configuration gear", ["hardware", "config", "settings", "host"]),
        "database": ("Database storage cylinder", ["storage", "data", "db", "sql", "record"]),
        "cloud": ("Cloud computing symbol", ["aws", "azure", "gcp", "remote", "saas"]),
        "cloud-server": ("Cloud-hosted server", ["cloud", "hosting", "remote", "vps"]),
        "cloud-data-connection": ("Cloud data pipeline", ["cloud", "data", "pipeline", "etl", "sync"]),
        "router": ("Network router device", ["network", "switch", "gateway", "lan"]),
        "wifi": ("WiFi wireless signal", ["wireless", "internet", "network", "hotspot"]),
        "network": ("Network connections diagram", ["lan", "wan", "topology", "nodes"]),
        "globe": ("Globe / internet", ["world", "web", "internet", "global", "www"]),
        "globe-2": ("Alternative globe icon", ["world", "web", "internet", "global"]),
        "world": ("World map symbol", ["global", "earth", "planet", "international"]),
        "map-pin": ("Location marker pin", ["location", "geo", "address", "place", "gps"]),
        "building": ("Building / office block", ["office", "company", "headquarters", "facility"]),
        "bridge": ("Bridge connecting two sides", ["connection", "link", "gateway", "span"]),
        "buildings": ("Multiple buildings / cityscape", ["city", "urban", "complex", "campus"]),
        "home": ("Home / homepage", ["house", "main", "landing", "start"]),
        "bolt": ("Lightning bolt / power", ["energy", "power", "electricity", "fast", "surge"]),
    },
    "people": {
        "user": ("Single user / person", ["person", "account", "profile", "individual"]),
        "users": ("Group of users", ["team", "group", "people", "multiple", "staff"]),
        "user-circle": ("User in circular avatar", ["avatar", "profile", "account", "person"]),
        "user-shield": ("User with security shield", ["admin", "protected", "guard", "secure-user"]),
        "user-check": ("User with checkmark (verified)", ["verified", "confirmed", "approved", "active"]),
        "user-plus": ("Add new user", ["register", "signup", "invite", "create-user"]),
        "user-minus": ("Remove user", ["delete", "deactivate", "remove-user"]),
        "user-x": ("User blocked / rejected", ["blocked", "denied", "banned", "reject"]),
        "user-star": ("Star user / premium user", ["premium", "vip", "featured", "favorite-user"]),
        "id-badge": ("ID badge / identification", ["card", "identity", "credential", "pass"]),
        "id-badge-2": ("Alternative ID badge", ["card", "identity", "credential", "visitor"]),
        "certificate": ("Certificate / diploma", ["award", "qualification", "credential", "document"]),
        "shield-user": ("Shield protecting user", ["security", "protection", "guard", "safe"]),
        "robot": ("Robot / automation", ["ai", "bot", "automation", "machine-learning", "assistant"]),
        "face": ("Human face", ["person", "identity", "biometric", "avatar"]),
        "mood-smile": ("Smiling face / positive", ["happy", "success", "positive", "satisfied"]),
    },
    "ui": {
        "check": ("Checkmark / done", ["done", "yes", "confirm", "complete", "tick"]),
        "x": ("X mark / close / cancel", ["close", "cancel", "no", "delete", "wrong", "cross"]),
        "circle-check": ("Checkmark in circle", ["done", "verified", "confirmed", "complete"]),
        "circle-x": ("X in circle (rejected)", ["cancel", "close", "failed", "error", "blocked"]),
        "circle-dot": ("Circle with center dot", ["target", "point", "marker", "node"]),
        "alert-circle": ("Alert in circle (info)", ["warning", "notice", "attention", "caution"]),
        "alert-triangle": ("Warning triangle", ["warning", "caution", "danger", "risk", "hazard"]),
        "info-circle": ("Information circle (i)", ["info", "help", "details", "about", "note"]),
        "help-circle": ("Help / question mark", ["question", "support", "faq", "unknown"]),
        "bookmark": ("Bookmark / save", ["save", "mark", "favorite", "remember"]),
        "star": ("Star / favorite", ["favorite", "rating", "review", "featured", "premium"]),
        "heart": ("Heart / like", ["like", "love", "favorite", "appreciate"]),
        "flag": ("Flag / milestone", ["milestone", "marker", "priority", "report"]),
        "flag-2": ("Alternative flag", ["milestone", "marker", "priority"]),
        "tag": ("Tag / label", ["label", "category", "keyword", "marker"]),
        "circle": ("Empty circle / bullet", ["bullet", "dot", "round", "shape"]),
        "square": ("Empty square / checkbox", ["box", "shape", "container", "frame"]),
        "square-check": ("Checked checkbox", ["done", "selected", "complete", "tick-box"]),
        "dots": ("Three dots / more options", ["menu", "more", "options", "ellipsis", "loading"]),
        "arrow-right": ("Right arrow / next", ["forward", "next", "proceed", "go"]),
        "arrow-left": ("Left arrow / back", ["back", "previous", "return", "undo"]),
        "arrow-up": ("Up arrow / increase", ["up", "increase", "rise", "ascend"]),
        "arrow-down": ("Down arrow / decrease", ["down", "decrease", "fall", "descend"]),
        "chevron-right": ("Right chevron / expand", ["next", "expand", "forward", "detail"]),
        "chevron-down": ("Down chevron / collapse", ["down", "collapse", "expand", "detail"]),
        "minus": ("Minus / remove / subtract", ["remove", "subtract", "less", "delete"]),
        "plus": ("Plus / add / create", ["add", "create", "new", "insert", "increase"]),
        "equals": ("Equals sign / compare", ["equal", "same", "compare", "match"]),
    },
    "development": {
        "terminal": ("Terminal / command line", ["cli", "shell", "console", "bash", "cmd"]),
        "terminal-2": ("Alternative terminal icon", ["cli", "shell", "console", "prompt"]),
        "code": ("Code / source file", ["programming", "developer", "syntax", "script"]),
        "source-code": ("Source code view", ["code", "programming", "view", "editor"]),
        "git-branch": ("Git branch", ["version-control", "branch", "vcs", "fork"]),
        "git-commit": ("Git commit", ["version-control", "commit", "save", "checkpoint"]),
        "git-pull-request": ("Pull request / merge request", ["pr", "review", "merge-request", "contribute"]),
        "git-merge": ("Git merge", ["version-control", "merge", "combine", "integrate"]),
        "bug": ("Bug / defect", ["error", "defect", "issue", "insect", "debug"]),
        "settings": ("Settings / preferences gear", ["config", "preferences", "gear", "options"]),
        "settings-cog": ("Settings cog (alternative)", ["config", "gear", "options", "mechanism"]),
        "tool": ("Tool / utility", ["utility", "implement", "build", "craft"]),
        "wrench": ("Wrench / fix / repair", ["fix", "repair", "maintain", "configure"]),
        "puzzle": ("Puzzle piece / plugin", ["plugin", "extension", "module", "component"]),
        "api": ("API / interface", ["interface", "endpoint", "service", "rest", "graphql"]),
        "binary": ("Binary numbers", ["binary", "bits", "data", "encoding", "0101"]),
        "binary-tree": ("Binary tree structure", ["tree", "hierarchy", "data-structure", "algorithm"]),
        "command": ("Command / keyboard shortcut", ["shortcut", "key", "hotkey", "cmd"]),
        "container": ("Container / Docker", ["docker", "kubernetes", "pod", "package", "isolate"]),
        "components": ("UI components / modules", ["modules", "parts", "elements", "blocks"]),
    },
    "communication": {
        "mail": ("Email / mail envelope", ["email", "message", "inbox", "letter"]),
        "mail-opened": ("Opened email", ["read", "opened", "email", "viewed"]),
        "mail-check": ("Email with checkmark", ["sent", "delivered", "confirmed", "email"]),
        "send": ("Send / transmit", ["submit", "deliver", "dispatch", "forward"]),
        "message": ("Message / chat", ["chat", "text", "conversation", "reply"]),
        "message-circle": ("Message in circle", ["chat", "comment", "bubble", "dialog"]),
        "message-2": ("Alternative message icon", ["chat", "text", "conversation"]),
        "bell": ("Notification bell", ["alert", "notify", "reminder", "alarm"]),
        "bell-ringing": ("Ringing bell / urgent alert", ["urgent", "alarm", "notification", "alert"]),
        "phone": ("Phone / telephone", ["call", "telephone", "contact", "dial"]),
        "phone-call": ("Active phone call", ["call", "active", "connected", "dial"]),
        "phone-outgoing": ("Outgoing call", ["call", "outgoing", "dial-out"]),
        "phone-incoming": ("Incoming call", ["call", "incoming", "ringing", "receive"]),
        "video": ("Video / camera", ["camera", "stream", "record", "media", "film"]),
        "video-plus": ("Add video / create video", ["record", "create", "add-video", "stream"]),
        "device-tv": ("Television / monitor", ["tv", "screen", "display", "monitor"]),
        "broadcast": ("Broadcast / multicast", ["radio", "stream", "publish", "transmit"]),
        "antenna": ("Antenna / signal", ["signal", "radio", "wireless", "tower", "receiver"]),
        "signal-4g": ("4G cellular signal", ["cellular", "mobile", "lte", "wireless"]),
        "signal-5g": ("5G cellular signal", ["cellular", "mobile", "5g", "wireless", "fast"]),
    },
    "files": {
        "file": ("Generic file", ["document", "page", "sheet"]),
        "file-text": ("Text file", ["document", "txt", "notes", "page", "text"]),
        "file-code": ("Code file", ["source", "script", "programming", "file"]),
        "file-spreadsheet": ("Spreadsheet file", ["excel", "csv", "data", "table", "xls"]),
        "file-download": ("Download file", ["save", "fetch", "transfer", "export"]),
        "file-upload": ("Upload file", ["send", "transfer", "import", "attach"]),
        "file-check": ("Verified file", ["approved", "verified", "checked", "file"]),
        "file-x": ("Deleted / rejected file", ["removed", "failed", "error", "file"]),
        "files": ("Multiple files", ["documents", "batch", "folder", "collection"]),
        "folder": ("Folder / directory", ["directory", "group", "container", "organize"]),
        "folder-open": ("Open folder", ["browse", "directory", "open", "contents"]),
        "folder-plus": ("Create new folder", ["new", "add", "create", "directory"]),
        "file-type-pdf": ("PDF file", ["pdf", "document", "adobe", "portable"]),
        "file-type-doc": ("Word document", ["doc", "word", "document", "microsoft"]),
        "file-type-csv": ("CSV data file", ["csv", "data", "export", "spreadsheet"]),
        "file-type-html": ("HTML web file", ["html", "web", "page", "markup"]),
        "file-type-zip": ("ZIP archive", ["zip", "archive", "compressed", "package"]),
        "file-type-xls": ("Excel spreadsheet", ["excel", "spreadsheet", "microsoft", "xls"]),
        "file-type-docx": ("Word document (docx)", ["docx", "word", "document", "microsoft"]),
        "file-type-ppt": ("PowerPoint presentation", ["ppt", "powerpoint", "slides", "presentation"]),
        "file-type-txt": ("Plain text file", ["txt", "text", "plain", "notes"]),
        "file-type-png": ("PNG image file", ["png", "image", "picture", "photo"]),
        "file-type-jpg": ("JPG image file", ["jpg", "jpeg", "image", "picture", "photo"]),
        "file-symlink": ("Symbolic link file", ["symlink", "shortcut", "alias", "link"]),
        "file-diff": ("File diff / changes", ["diff", "compare", "changes", "patch"]),
    },
    "business": {
        "briefcase": ("Briefcase / work", ["work", "business", "job", "professional", "career"]),
        "presentation": ("Presentation / slides", ["slides", "pitch", "deck", "keynote"]),
        "presentation-analytics": ("Presentation with charts", ["analytics", "report", "slides", "data"]),
        "chart-bar": ("Bar chart", ["graph", "bars", "statistics", "data", "compare"]),
        "chart-line": ("Line chart / trend", ["graph", "trend", "statistics", "data", "progress"]),
        "chart-pie": ("Pie chart", ["graph", "proportion", "distribution", "statistics"]),
        "chart-dots": ("Scatter plot chart", ["graph", "scatter", "points", "correlation", "data"]),
        "chart-arrows": ("Chart with arrows (change)", ["graph", "change", "delta", "comparison"]),
        "trending-up": ("Upward trend arrow", ["growth", "increase", "improvement", "positive"]),
        "trending-down": ("Downward trend arrow", ["decline", "decrease", "negative", "loss"]),
        "target": ("Target / goal / objective", ["goal", "aim", "objective", "kpi", "success"]),
        "trophy": ("Trophy / achievement", ["winner", "award", "first-place", "champion"]),
        "award": ("Award / recognition", ["prize", "honor", "achievement", "medal"]),
        "certificate-2": ("Certificate (alt style)", ["credential", "qualification", "document"]),
        "report-money": ("Financial report", ["finance", "money", "budget", "accounting"]),
        "report-analytics": ("Analytics report", ["analysis", "metrics", "insights", "data"]),
        "currency-rupee": ("Indian Rupee currency", ["inr", "rupee", "india", "money", "₹"]),
        "cash": ("Cash / money", ["money", "currency", "banknotes", "payment"]),
        "wallet": ("Wallet / funds", ["money", "funds", "payment", "finance"]),
        "receipt": ("Receipt / invoice", ["invoice", "bill", "payment", "transaction"]),
    },
    "misc": {
        "lock": ("Locked / secured", ["locked", "secure", "closed", "padlock", "privacy"]),
        "lock-open": ("Unlocked / open access", ["unlocked", "open", "unlock", "access"]),
        "key": ("Key / access key", ["access", "password", "credential", "security", "apikey"]),
        "shield": ("Security shield", ["security", "protection", "defence", "guard", "safe"]),
        "shield-check": ("Verified shield", ["secure", "verified", "protected", "trusted"]),
        "shield-lock": ("Shield with lock", ["security", "encryption", "protected", "secure"]),
        "eye": ("Eye / view / inspect", ["view", "watch", "observe", "inspect", "visible"]),
        "eye-check": ("Eye with check (viewed)", ["seen", "viewed", "confirmed", "watched"]),
        "eye-off": ("Eye off / hidden", ["hidden", "invisible", "private", "hide", "masked"]),
        "clock": ("Clock / time", ["time", "watch", "duration", "schedule", "hour"]),
        "calendar": ("Calendar / date", ["date", "schedule", "month", "event", "planner"]),
        "calendar-event": ("Calendar with event", ["event", "appointment", "meeting", "schedule"]),
        "calendar-stats": ("Calendar with statistics", ["stats", "schedule", "tracking", "timeline"]),
        "history": ("History / log", ["log", "past", "timeline", "changes", "audit"]),
        "timeline": ("Timeline view", ["chronology", "sequence", "events", "history"]),
        "filter": ("Filter / refine", ["search", "refine", "narrow", "sort", "query"]),
        "search": ("Search / find", ["find", "lookup", "query", "magnify", "discover"]),
        "list": ("List / bullet list", ["items", "bullet", "ordered", "checklist"]),
        "list-check": ("List with checkmarks", ["todo", "checklist", "tasks", "complete"]),
        "columns": ("Columns / grid layout", ["layout", "grid", "columns", "table", "structure"]),
        "layout": ("Page layout / grid", ["design", "grid", "template", "structure", "frame"]),
        "ruler": ("Ruler / measurement", ["measure", "size", "dimension", "precision", "scale"]),
        "clipboard": ("Clipboard / copy", ["copy", "paste", "board", "notes", "clip"]),
        "clipboard-check": ("Clipboard with check (task done)", ["task", "complete", "todo", "checked"]),
        "note": ("Note / annotation", ["annotation", "memo", "remark", "comment", "sticky"]),
        "bulb": ("Light bulb / idea", ["idea", "insight", "tip", "suggestion", "light"]),
        "flame": ("Flame / hot / trending", ["hot", "trending", "popular", "fire", "burn"]),
        "sparkles": ("Sparkles / new / special", ["new", "special", "magic", "highlight", "shine"]),
        "rocket": ("Rocket / launch / deploy", ["launch", "deploy", "release", "startup", "fast"]),
    },
}


def main():
    index = {
        "version": "1.0",
        "source": "Tabler Icons (MIT License)",
        "url": "https://tabler.io/icons",
        "license": "MIT",
        "icon_count": 0,
        "categories": {},
    }

    total = 0

    for cat_dir in sorted(ICON_DIR.iterdir()):
        if not cat_dir.is_dir():
            continue

        cat_name = cat_dir.name
        cat_meta = METADATA.get(cat_name, {})
        cat_icons = []

        for svg_file in sorted(cat_dir.glob("*.svg")):
            icon_name = svg_file.stem
            description, tags = cat_meta.get(icon_name, (icon_name, [icon_name]))
            cat_icons.append({
                "name": icon_name,
                "file": f"{cat_name}/{icon_name}.svg",
                "description": description,
                "tags": tags,
            })
            total += 1

        index["categories"][cat_name] = cat_icons

    index["icon_count"] = total

    with open(INDEX_PATH, "w", encoding="utf-8") as f:
        json.dump(index, f, indent=2, ensure_ascii=False)

    print(f"Index created: {INDEX_PATH.name}")
    print(f"  {total} icons across {len(index['categories'])} categories")

    # Print summary
    for cat, icons in index["categories"].items():
        print(f"  {cat}: {len(icons)} icons")


if __name__ == "__main__":
    main()