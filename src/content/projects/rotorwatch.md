---
name: rotorwatch
line: Finds the weak motor of a drone
photo: A drone motor with a propeller, the end of one blade broken off
place: 4
code:
  - { repo: rotorwatch }
---

A worn motor or a chipped propeller is hard to see, because the autopilot makes up for it. The correction stays in the flight log, and rotorwatch reads there which motor is weak and by how much. It works on simulated flights with ArduPilot. On real flights it does not work yet. In Python.
