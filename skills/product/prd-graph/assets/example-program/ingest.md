# Email and calendar ingest

Area: Data
Status: draft
Depends on: identity-and-access, data-model

## Problem statement

Most of what happens with a customer lives in email and calendars, and none of it reaches the CRM unless someone copies it over. That copying is the main reason records go stale.

## Summary

Connect a user's inbox and calendar, turn messages and meetings into activity on the right records, and let the user control what is shared with the team. Phone calls and chat tools are out of scope.

## Requirements

### Connect and import

- **FR-1.1** A user shall be able to connect their email and calendar in under two minutes. Depends on: identity-and-access/FR-1.1
- **FR-1.2** The product shall attach each imported message and meeting to the matching contact record. Depends on: data-model/FR-1.1
- **FR-1.3** The product should import the previous 12 months of mail for contacts the user already has.

### Privacy

- **FR-2.1** The user shall be able to mark a message or a whole contact as private so teammates cannot see it. Depends on: identity-and-access/FR-2.1
- **FR-2.2** The product shall not store the body of a message marked private. Depends on: FR-2.1

## Open questions

- **Q1** Do we ingest shared mailboxes at launch? Affects: FR-1.1
- **Q2** How do we treat personal email that lands in a work inbox? Affects: P2
