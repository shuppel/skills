# Pipeline view

Area: Interface
Status: draft
Depends on: data-model

## Problem statement

Managers ask reps to update deals so the pipeline can be reviewed, and reps update it just before the meeting. The numbers are wrong most of the week.

## Summary

A board of deals by stage that agents keep current, where every change shows who or what made it and can be reversed. Forecast reports are out of scope.

## Requirements

### Board

- **FR-1.1** The view shall show every open deal in its current stage. Depends on: data-model/FR-1.1
- **FR-1.2** A user shall be able to move a deal to another stage by dragging it. Depends on: FR-1.1
- **FR-1.3** The view should show which changes an agent made. Depends on: agent-runtime/FR-2.1

### Review

- **FR-2.1** A manager shall be able to see what changed in the pipeline since a chosen date. Depends on: data-model/FR-1.2
- **FR-2.2** The view should let a manager filter by owner and by stage. Depends on: FR-1.1

## Open questions

- **Q1** Do managers need a forecast on this screen at launch? Affects: P2
