# Memory

Area: Agents
Status: draft
Depends on: data-model, agent-runtime

## Problem statement

Agents forget everything between tasks, so they ask the same questions and repeat advice. People lose trust when the product behaves as if it has never met the customer.

## Summary

A memory layer that gives an agent what the team already knows about a customer, built from records and ingested conversations, and that a person can read and correct. Cross-customer insights are out of scope.

## Requirements

### Recall

- **FR-1.1** The memory shall return what is known about a contact within 2 seconds. Depends on: data-model/FR-1.1
- **FR-1.2** The memory shall include facts from ingested messages and meetings. Depends on: ingest/FR-1.2
- **FR-1.3** Every remembered fact shall point back to its source. Depends on: FR-1.2

### Correction

- **FR-2.1** A user shall be able to correct or delete a remembered fact. Depends on: FR-1.3
- **FR-2.2** The memory should stop using a fact once a user has corrected it. Depends on: FR-2.1, agent-runtime/FR-2.1

## Open questions

- **Q1** Do facts expire, and after how long? Affects: FR-1.1, FR-2.2
