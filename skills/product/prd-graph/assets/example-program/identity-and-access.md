# Identity and access

Area: Platform
Status: approved

## Problem statement

Customers will not connect their inbox to a CRM unless they trust who can see it. Today every product in this category treats permissions as an afterthought, so admins either over-share or block adoption.

## Summary

Single sign-on, roles, and an audit log. Every other PRD in the program relies on these. Fine-grained per-record sharing is out of scope for the first release.

## Requirements

### Sign-in

- **FR-1.1** The product shall let a user sign in with their company's single sign-on provider.
- **FR-1.2** The product shall give every action a verified identity, whether a person or an agent performed it. Depends on: FR-1.1

### Roles and audit

- **FR-2.1** An admin shall be able to give each user one of three roles: owner, member or viewer.
- **FR-2.2** The product shall record who did what and when for every change to a record, kept for at least 12 months. Depends on: FR-1.2
- **FR-2.3** An admin should be able to export the audit log as a file.

## Open questions

- **Q1** Do customers need SCIM provisioning at launch, or is manual invite enough? Affects: FR-1.1
