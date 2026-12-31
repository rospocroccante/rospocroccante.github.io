---
name: rotorwatch
line: Finds the weak motor of a drone
photo: A drone motor with a propeller, the end of one blade broken off
place: 4
code:
  - { repo: rotorwatch }
---

A worn motor or a chipped propeller is hard to see on a drone, because the autopilot makes up for it. The correction stays in the flight log, and rotorwatch reads there which motor is weak and by how much.

In steady flight the turning forces on a drone cancel out. When one motor is weak, the autopilot keeps correcting in the same direction, and that direction points at the motor. The program is in Python. On ordinary simulated flights with ArduPilot it finds most of the weak motors. On real flights it is not reliable, because there the balance changes between flights even when nothing is broken.
