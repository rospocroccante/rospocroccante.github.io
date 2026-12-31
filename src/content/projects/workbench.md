---
name: C workbench
line: Lists and dictionaries, built from pointers
photo: A steel cabinet with small drawers, one of them open
place: 13
school: true
code:
  - { repo: AIV-Workbench, lines: 'src/aiv_dict.c#L83-L121' }
---

Many languages come with lists and dictionaries. C does not, so I wrote them: a list that grows as you fill it, a linked list, and a dictionary that finds an entry without looking through all of them.

When the first list is full it asks for twice the room, so it seldom has to ask. The dictionary turns a key into a number that says which drawer to open. A school project at AIV, the game academy in Rome.
