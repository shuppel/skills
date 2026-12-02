# AI-native CRM

## Problem statement

Sales teams spend more time updating a CRM than talking to customers. Notes go stale, follow-ups slip, and no one trusts the pipeline numbers. Adding a chat box to an old CRM does not fix this, because the data model and the workflows were built for people typing into forms.

## Summary

We are building a CRM where agents keep the records current and do the routine work, and people review and decide. The program is eight PRDs: sign-in and permissions, the record model, email and calendar ingest, an agent runtime, a memory layer, lead scoring, outreach drafting and the pipeline view. Billing, mobile apps and third-party marketplace integrations are out of scope.

## Open questions

- **Q1** Do we build on one model provider or several? Affects: agent-runtime, memory
- **Q2** Which regions must customer data stay in at launch? Affects: data-model, ingest
