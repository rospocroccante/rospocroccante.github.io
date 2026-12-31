---
name: lurkd
line: Lets a coding agent read forums
photo: A green wooden speech bubble on a steel stand, with one sleepy eye
place: 6
code:
  - { repo: lurkd }
---

An AI agent that searches the web tends to miss forums, and some of them open only after a login. lurkd opens the thread in a browser on your own machine and hands it to the agent as text, with the names of the authors replaced.

You do the login yourself, in a window that lurkd opens. On the forum the agent can only read, because lurkd checks the browser's requests and stops all but pages and searches. A post can contain orders for an AI, so each thread comes with a warning not to follow them. Forums that forbid automatic reading start switched off. In TypeScript, for macOS and Linux.
