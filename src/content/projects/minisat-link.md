---
name: minisat-link
line: Commands for a satellite over a bad link
photo: A small satellite with two solar panels, hanging in a studio
place: 1
code:
  - { repo: minisat-link }
---

The link loses commands, damages them and delivers some of them twice. The satellite still runs each one at most once, even when its power fails halfway. The flight program is in C++ and the ground station in Python. Both run on a laptop, and the radio link between them is simulated.
