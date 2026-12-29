# Locks by database

Read the section for each database `scan` found. The first list is what to judge by reading, after the script has run. Cite a line for every answer, and record problems under `findings`.

## Supabase

Browsers talk to the database directly, so a table is as safe as its policies.

- Read each condition as an attacker: does it tie the row to `auth.uid()`, or to a value the caller sends?
- A policy with no `to` applies to everyone, signed in or not. One named "service role" with `using (true)` and no `to` is open to the world. The service key needs no policy.
- A role column is only safe if users can't update it. Check that no update policy or grant lets a person change their own `role`, `team_id` or `plan`.
- Policies add up. One wide policy undoes the strict ones beside it, unless it is `as restrictive`.
- Server code that uses the service key skips every policy, so its route must check the caller itself.
- On the server, trust `getUser()` or `getClaims()`. `getSession()` alone reads what the browser sent.
- Grants: from 30 October 2026 new tables in `public` get none by default. Older tables usually still have them. A missing grant is not a reason to leave row security off.
- `storage.objects` needs policies too, tied to the bucket and the owner's folder.
- Realtime channels and any schema added to `[api] schemas` follow the same rules.

## Postgres

- Which login does the app use? Look for the connection string's variable and any `create role`. An owner or superuser skips row security.
- With no row security, the app is the only lock. Trace each table to its routes and check that queries filter by the user or tenant.
- If policies read `current_setting(...)`, the value must be set inside the same transaction as the query.
- If PostgREST, Hasura or Neon's Data API serves it, treat it like Supabase.

## MySQL and MariaDB

- There is no row security, so the app is the only lock. Trace tables and check ownership filters.
- One login for the app, with only the verbs it uses, and not from `%`.
- Views run with their definer's rights unless they say `sql security invoker`.

## SQLite, libSQL, Turso and D1

- There are no users or roles. Whoever can open the file can read all of it, and every rule lives in the app.
- Trace every table to its routes, and check that each query filters by owner.
- The file must be outside any folder the site serves, and out of git. So must its `-wal` and `-shm` files and its backups.
- Hosted versions use a token. It must stay on the server, and a browser token must be read-only and narrow.

## MongoDB

- The server must ask for a login, and its address must not be open to the internet.
- The app's login should not be `root`, `dbOwner` or `readWriteAnyDatabase`.
- Check that queries filter by owner, and that a request body never goes into a filter unchecked: `{"$ne": null}` matches everything.

## Firebase

- Rules decide everything for browsers. The Admin SDK skips them, so its routes need their own check.
- `request.auth != null` admits anyone who can sign up, often anyone at all.
- Rules add up, and an outer match can't be tightened by an inner one.
- On writes, check `request.resource.data`, so that users can't set their own role or another person's id.
- Role claims must be set by the Admin SDK, not copied from a document the user can edit.
- Realtime Database: a `true` on a parent can't be taken back further down.

---

The databases below are not checked by the script. Go through the whole list by hand.

## SQL Server

- Row filters need `create security policy … with (state = on)`. Without one, the app is the only lock.
- The app must not sign in as `sa` or as a member of `db_owner`.
- Look for grants to `public`, and for `execute as owner` in procedures.

## DynamoDB

- The lock is IAM. Look in Terraform, CDK, SAM or `serverless.yml` for `dynamodb:*` and for `"Resource": "*"`.
- If browsers hold AWS credentials, a `dynamodb:LeadingKeys` condition must tie them to their own keys.
- Otherwise the app is the only lock, so check that the key comes from the session and not from the request.

## Redis

- It must ask for a password (`requirepass` or ACL users) and must not publish its port to the internet.
- Hosted versions with a REST token: the token stays on the server, and any browser token is read-only.
- If it holds sessions, whoever reads it can become any user.

## Convex

- Every exported `query`, `mutation` and `action` is public. Each needs `ctx.auth.getUserIdentity()` or a wrapper that calls it.
- Server-only functions should use the `internal` versions.
- An id in the arguments must be checked against the caller.

## PocketBase

- In a collection's rules, `null` is locked to superusers and an empty string is open to everyone.
- Check list, view, create, update and delete separately, and that users can't set their own role field.

## Any other database

Answer five questions, each with a line of code:

1. Who can open a connection, and does it ask for a login?
2. Can it tell the app's users apart? If not, the app is the only lock.
3. Which login does the app use, and what can that login do?
4. What does someone get by default when nobody wrote a rule?
5. What skips the rules: an owner, an admin key, a view, a stored function?
