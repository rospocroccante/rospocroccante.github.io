---
name: Infection
line: One sick cell among thirty
photo: Round cells under a microscope, one of them red
dark: true
place: 8
school: true
code:
  - { repo: INFECTION, lines: 'Infection/Infection/FSM/NearInfected.cs#L9-L37' }
---

An illness spreads among cells that move about and bounce off each other. A healthy one that comes near a sick one turns yellow. If it stays close for a second it falls sick too, and if it gets away in time it is healthy again.

Each cell is a state machine with three states, each a class of its own. A sick cell stays sick. Written in C# in my first year at AIV, the game academy in Rome.
