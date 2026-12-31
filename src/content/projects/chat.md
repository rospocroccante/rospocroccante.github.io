---
name: Chat server
line: A chat on plain sockets
photo: An old network switch with four cables
place: 9
school: true
code:
  - { repo: PythonClientServerProject, lines: 'PythonProject/server.py#L32-L94' }
---

One terminal window runs the server, and every other one that you open on the same computer is a person in the chat. What one person writes, the server passes on to all the others.

A single thread serves everybody. It asks the operating system which connections have something to read and handles only those. Written in Python at AIV, the game academy in Rome.
