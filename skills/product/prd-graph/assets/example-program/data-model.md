# Record model

Area: Platform
Status: approved
Depends on: identity-and-access

## Problem statement

Forms and fixed fields force people to flatten a conversation into a few columns. The result is records that are easy to store and hard to trust or act on.

## Summary

Contacts, companies and deals as records with typed fields, a history of every change, and links between them. Custom fields are in scope. Importing from other CRMs is a separate PRD.

## Requirements

### Records

- **FR-1.1** The product shall store contacts, companies and deals as records that can be linked to each other.
- **FR-1.2** The product shall keep every change to a record, with the field, old value, new value and who changed it. Depends on: identity-and-access/FR-2.2
- **FR-1.3** An admin shall be able to add a custom field to any record type without engineering help.

### Quality

- **FR-2.1** The product shall flag two records as likely duplicates when their email addresses or names match. Depends on: FR-1.1
- **FR-2.2** The product should let a user merge duplicates and undo the merge for 30 days. Depends on: FR-2.1, FR-1.2

## Open questions

- **Q1** Where must customer data be stored for our first customers? Affects: FR-1.1
