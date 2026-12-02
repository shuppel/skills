# Outreach drafting

Area: Agents
Status: idea
Depends on: memory, agent-runtime

## Problem statement

Follow-up emails get written late, rushed or not at all. Templates feel generic, and customers can tell.

## Summary

An agent that drafts a follow-up from what the team knows about the customer and leaves it for the rep to review. It never sends without a person's approval. Sequences and bulk campaigns are out of scope.

## Requirements

### Drafting

- **FR-1.1** The agent shall draft a follow-up that refers to the last conversation with the contact. Depends on: memory/FR-1.3
- **FR-1.2** The agent should offer a short and a long version. Depends on: FR-1.1

### Approval

- **FR-2.1** The agent shall never send a message without a person's approval. Depends on: agent-runtime/FR-1.1
- **FR-2.2** The sent message shall appear under the approving user's name. Depends on: identity-and-access/FR-1.2

## Open questions

- **Q1** Do drafts go to the rep's own drafts folder or stay inside the product? Affects: FR-2.1
