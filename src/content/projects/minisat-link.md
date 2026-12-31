---
name: minisat-link
line: Commands for a satellite over a bad link
photo: A small satellite with two solar panels, hanging in a studio
place: 1
code:
  - { repo: minisat-link }
---

When a command to a satellite gets no answer, the ground cannot tell whether the command was lost or only the reply. If it sends the command again, the satellite may run it twice. This one does not, even when its power fails halfway.

It writes down the number of a command before running it and again afterwards, in memory that survives a power cut. When the same number comes in again, it at most repeats its answer. The flight program is in C++ and the ground station in Python. Both run on a laptop, and the radio link and the power cuts are simulated.
