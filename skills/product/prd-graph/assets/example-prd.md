# Earbuds auto-pause

## Problem statement

People who listen on wireless earbuds take one out to hear someone speak, and the audio keeps playing. They miss what was said, scramble for the phone to pause, and lose their place in podcasts and audiobooks. Today the only fix is a manual pause, which takes two to three seconds and a free hand.

## Summary

We are adding auto-pause: the earbuds notice when an earbud leaves the ear, and the paired phone pauses playback, then resumes it when the earbud returns. Users can turn it off. This release covers one-earbud and two-earbud removal on phones only. Smart speakers, TVs and per-app rules are out of scope.

## Requirements

### Wear detection

- **FR-1.1** The earbuds shall report removal of an earbud from the ear within 300 ms.
- **FR-1.2** The earbuds shall not report removal while the user is adjusting fit with the earbud still in the ear. Depends on: FR-1.1
- **FR-1.3** The earbuds should ignore wear sensors while the charging case lid is closed. Depends on: FR-1.1

### Playback control

- **FR-2.1** The phone shall pause audio within 500 ms of receiving a removal report. Depends on: FR-1.1
- **FR-2.2** The phone shall resume playback only when auto-pause was the reason it paused. Depends on: FR-2.1
- **FR-2.3** The phone should resume playback within 1 s when an earbud is back in the ear within the resume window. Depends on: FR-2.2
- **FR-2.4** The phone shall keep playing when the user removes one earbud and has chosen single-earbud listening. Depends on: FR-3.1

### Settings and feedback

- **FR-3.1** The user shall be able to turn auto-pause on and off in the phone's settings.
- **FR-3.2** The earbuds should play a short tone when auto-pause triggers. Depends on: FR-2.1
- **FR-3.3** The phone shall keep the auto-pause setting after a restart or a change of paired earbuds. Depends on: FR-3.1

## Open questions

- **Q1** Is a 30 second resume window right, or should the user choose it? Affects: FR-2.3
- **Q2** Do optical sensors alone meet 300 ms in cold weather, or do we need capacitive sensors too? Affects: FR-1.1, FR-1.2
- **Q3** Do we ship auto-pause switched on by default? Affects: P3
- **Q4** Do the two phone platforms pause at the same speed, or does one need a looser target? Affects: FR-2.1
