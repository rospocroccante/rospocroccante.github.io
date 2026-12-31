---
name: repo-tidy
line: Writes the missing descriptions on GitHub
photo: Archive boxes, one of them with a card in its label holder
place: 11
code:
  - { repo: repo-tidy }
---

On GitHub a project can have a one-line description and a few topics. Without them it is harder to find by searching. repo-tidy goes through your projects in one run and proposes a line and topics for each.

A language model writes them, by default on your own machine. The source files are never opened. The model gets facts such as the languages, the names of the build files and the start of the README, and is told to add nothing of its own. A normal run only shows the differences, and nothing on GitHub changes until you ask for it. In Python.
