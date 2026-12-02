# Agent runtime

Area: Agents
Status: draft
Depends on: identity-and-access

## Problem statement

Agents that act on customer data without limits are a liability, and agents that ask permission for everything are useless. Teams need a clear, enforceable limit on what each agent may do.

## Summary

A runtime that runs agents with explicit permissions, logs everything they do, and stops them when they step outside their limits. Building individual agents is covered by other PRDs.

## Requirements

### Running agents

- **FR-1.1** The runtime shall run an agent only with the permissions it was granted.
- **FR-1.2** The runtime shall act as a named identity for every agent action. Depends on: identity-and-access/FR-1.2
- **FR-1.3** The runtime should stop an agent that exceeds its time or cost budget.

### Oversight

- **FR-2.1** A user shall be able to see every action an agent took and the reason it gave. Depends on: FR-1.2
- **FR-2.2** A user shall be able to undo an agent's change to a record. Depends on: FR-2.1

## Open questions

- **Q1** Is one model provider enough for the first release? Affects: FR-1.1, FR-1.3
