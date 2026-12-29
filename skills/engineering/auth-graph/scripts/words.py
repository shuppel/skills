"""Says every finding in plain words: what is wrong, what could happen, and what to do.

The reader may never have written code. Terms a developer needs go in the finding's `code`.
"""

ACCEPT = "If it is meant to be public, tell Claude so, and why. Otherwise "

PLAIN = {
    # App code
    "route": ("Anyone can {use}",
              "Nothing checks who is asking, so a stranger can use it too.",
              ACCEPT + "check that the person is signed in, and allowed, before it does anything."),
    "route-service": ("Anyone who can reach this service can {use}",
                      "Nothing here checks who is asking. If another service is meant to check first, a caller who goes around it gets straight in.",
                      ACCEPT + "check the caller here as well."),
    "unread": ("Nobody has checked who can {use}",
               "It may be open to anyone.",
               "Ask Claude to read it and add what it finds."),
    "unused-gate": ("The check {on} is written but never used",
                    "Something may have been left open that this was meant to protect.",
                    "Find out what it was for. Then use it, or delete it."),
    "unused-role": ("The role {on} doesn't open anything",
                    "People may have this role and expect it to matter, but no check asks for it.",
                    "Decide what this role should allow, or remove it."),

    # Apps and their databases
    "shared-database": ("{apps} share the {on} database",
                        "A mistake in any one of them can expose the data of the others.",
                        "Check that sharing is intended. If it is, give each app its own login that opens only the tables it needs."),
    "unclear-database": ("Can't tell which {kind} database {on} uses",
                         "Its data can't be checked until this is known.",
                         "Ask a developer which one it is, then add it to authgraph.json."),
    "hidden-tables": ("{on} is used, but its tables aren't in the code",
                      "Any locks it has can't be seen from here, so it hasn't been checked.",
                      "Add the files that create its tables, or check its settings in the live database."),
    "uncounted-databases": ("{started} {kind} databases are started, but only {seen} can be told apart",
                            "One of them may not be checked at all.",
                            "Ask a developer which app uses which, then add them to authgraph.json."),
    "unplaced-sql": ("Can't tell which database {on} belongs to",
                     "The tables and rules in it haven't been checked.",
                     "Ask a developer, then add it to authgraph.json."),
    "untraced": ("Nobody has traced who can reach {on}",
                 "This kind of database can't tell your users apart, so only the app protects this table.",
                 "Find what in the app reads or changes it, and confirm each one checks the person first."),
    "by-hand": ("{on} needs to be checked by a person",
                "This tool can't check it automatically, so any problems won't show here.",
                "Ask Claude to go through its list."),

    # Tables and their rules
    "row-off": ("The lock on {on} is switched off",
                "Your app's public key ships inside the app. With it, a stranger may be able to read or change everything in {on}.",
                "Switch the lock on, then add a rule for who may see which rows. Until there is a rule, the app is locked out too."),
    "row-ignored": ("{on} has rules, but they aren't being used",
                    "The lock on this table is switched off, so its rules do nothing.",
                    "Switch the lock on. The rules already written will start to work."),
    "row-partial": ("{on} has no lock, though other tables do",
                    "If the app misses a check, one customer could see another's data here.",
                    "Find out if it holds anything private. If so, give it the same lock as the others."),
    "wide-read": ("{who} can read everything in {table}",
                  "Anything private in it, such as names, emails or messages, is exposed.{strangers}",
                  ACCEPT + "limit it to each person's own rows, or to a role."),
    "wide-change": ("{who} can change everything in {table}",
                    "They could alter or delete other people's data.{strangers}",
                    "Limit it to each person's own rows, or to a role."),
    "wide-read-change": ("{who} can read and change everything in {table}",
                         "They could copy, alter or delete other people's data.{strangers}",
                         "Limit it to each person's own rows, or to a role."),
    "given-away": ("People can give away rows in {table}",
                   "The rule checks who owns a row before a change but not after, so someone can put another person's name on it.",
                   "Make the same check after the change."),
    "editable-claim": ("A rule on {table} trusts something users can edit",
                       "A person could change their own details to pass it, for example by calling themselves an admin.",
                       "Keep roles somewhere only your server can write, and check that instead."),
    "view": ("{on} may show rows people shouldn't see",
             "It is a saved view of other tables, and it skips their locks.",
             "Make the view follow the locks. It is a one-line change."),
    "stored-view": ("{on} is a copy of data that can't be locked",
                    "Anyone allowed to open it sees all of it.",
                    "Move it where the app's public key can't reach, or remove access to it."),
    "function-open": ("{who} can run {on}, which skips the locks",
                      "It runs with full rights over the data. {checked}",
                      "Have a developer confirm that is safe, or limit who can run it."),
    "function-path": ("{on} could be tricked into using the wrong thing",
                      "It runs with full rights but doesn't say exactly where to find what it uses, so a fake could be swapped in.",
                      "Have a developer fix the places it looks. It is a one-line change."),
    "grant-to-public": ("Every login to this database can {does} {on}",
                        "A login meant for something small can still reach this table.",
                        "Allow only the logins that need it."),
    "strong-role": ("The login {on} skips every lock",
                    "If the app uses it, none of the rules on any table apply.",
                    "Make sure the app signs in with a different, weaker login."),
    "owner-skips": ("The locks may not apply to your own app",
                    "The login that created the tables can skip their locks. If the app uses that same login, the rules do nothing.",
                    "Give the app its own login, or make the locks apply to the owner too."),
    "identity-missing": ("The database may never be told who is asking",
                         "Some rules depend on {on}, and nothing in the code sets it, so they can't work as written.",
                         "Have a developer set it with every request."),
    "identity-shared": ("One person could be mistaken for another",
                        "Who is asking ({on}) is set for a whole connection, and connections are reused, so the next person can inherit it.",
                        "Set it again for each request, so it ends when the request does."),

    # Keys, logins and files
    "master-key-public": ("Your database's master key is sent to every visitor",
                          "Anyone who finds it can read, change or delete everything, because it skips every lock.",
                          "Replace the key today. Then use the new one only on the server."),
    "master-key-saved": ("A secret database key is saved in the code",
                         "Anyone who can see the code can read, change or delete everything.",
                         "Replace the key today. Then keep the new one in your secret settings, not in a file."),
    "password": ("A database password is saved in the code",
                 "Anyone who can see the code can use it to sign in to the database.",
                 "Change the password, then keep the new one in your secret settings."),
    "login-everything": ("The login {on} can do anything to every database",
                         "If the app is broken into, everything on that server goes with it.",
                         "Limit it to its own database and only what the app needs to do."),
    "login-anywhere": ("The login {on} works from anywhere",
                       "Anyone who gets its password can use it from their own computer.",
                       "Allow it only from the app's own address."),
    "no-login": ("This MongoDB database doesn't ask for a password",
                 "Anyone who can reach it can read, change or delete everything.",
                 "Turn on sign-in and set a strong password."),
    "file-public": ("Visitors can download your whole database",
                    "{on} is in a folder the website serves.",
                    "Move it out of that folder today, and treat what was in it as seen."),
    "file-saved": ("A copy of the database is saved with the code",
                   "Anyone who can see the code can open {on} and read what is in it.",
                   "Remove it from the code and from its history, unless it only holds sample data."),
    "public-files": ("Anyone with a link can open files in {on}",
                     "That is fine for things like logos, but not for people's documents.",
                     ACCEPT + "make it private."),
    "open-function": ("{on} runs for anyone who calls it",
                      "The usual sign-in check is turned off. That is normal for messages from another service, such as payments, if it checks they are real.",
                      "Confirm that it checks the caller itself."),
    "unseen-table": ("{on} is used by the app, but its lock can't be seen",
                     "It was probably made by hand on the website, so nothing here shows whether it is protected.",
                     "Bring the live settings into the code, then check again."),
    "unreadable-rules": ("Some database rules couldn't be read",
                         "They are put together while they run, so the tables they cover may show as unlocked here.",
                         "Check those tables in the live database."),

    # Firebase
    "no-rules": ("Your Firebase rules aren't in the code",
                 "Nothing here shows who can read or change your data.",
                 "Bring the live rules into the code, then check again."),
    "catch-all": ("One rule covers all of your data at once",
                  "Rules add up, so whatever this one allows, stricter rules can't take back.",
                  "Remove it, and write a rule for each kind of data."),
    "test-mode": ("Your data was left open in test mode",
                  "Until the date in this rule, anyone can use what it covers. After that date, the app stops working.",
                  "Replace it with rules that say who may do what."),
}

LEVELS = {"open": "Fix this", "unread": "Not checked yet", "look": "Check this", "accepted": "Accepted"}

WHO = {
    "anyone": "even without signing in",
    "signed in": "any account",
    "anon": "visitors who aren't signed in",
    "authenticated": "anyone who is signed in",
    "service_role": "your server's master key",
}
VERBS = {"select": "read", "insert": "add to", "update": "change", "delete": "delete from"}


USES = {"GET": "read from", "POST": "send data to", "PUT": "change things through", "PATCH": "change things through",
        "DELETE": "delete things through"}


def use(route):
    """A route such as `DELETE /posts` as something a person does."""
    method, _, address = route.partition(" ")
    return f"{USES.get(method, 'use')} {address}" if address else f"use {route}"


def joined(items):
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def finding(check, on, level, spot, code="", **details):
    """A flag in plain words, with the exact change for a developer kept apart in `code`."""
    title, risk, fix = (text.format(on=on, **details) for text in PLAIN[check])
    return {"check": check, "on": on, "level": level, "title": title, "risk": risk, "fix": fix,
            "code": code, "spot": spot}
