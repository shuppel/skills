# Lead scoring

Area: Agents
Status: idea
Depends on: memory

## Problem statement

Reps pick which leads to call by gut feel or by whoever shouted last. Rule-based scores go stale and no one knows why a lead ranked where it did.

## Summary

An agent that ranks leads from what the team knows and explains each ranking in plain words. It never contacts anyone. Forecasting is out of scope.

## Requirements

### Ranking

- **FR-1.1** The agent shall rank open leads using what the memory knows about them. Depends on: memory/FR-1.2
- **FR-1.2** The agent shall give a one-sentence reason for each lead's rank. Depends on: FR-1.1
- **FR-1.3** The agent should re-rank a lead within an hour of new activity on it. Depends on: FR-1.1

### Trust

- **FR-2.1** A user shall be able to mark a ranking as wrong, with a reason. Depends on: FR-1.2
- **FR-2.2** The agent should use those corrections in later rankings. Depends on: FR-2.1

## Open questions

- **Q1** How do we measure whether the ranking is better than what reps do today? Affects: FR-1.1
