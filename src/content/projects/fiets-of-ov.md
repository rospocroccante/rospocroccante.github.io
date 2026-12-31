---
name: Fiets of OV
line: Bike or public transport, decided by the rain
photo: A toy bicycle ahead of the rain on a map of Amsterdam
place: 5
code:
  - { repo: fiets-of-ov-frontend, part: app }
  - { repo: fiets-of-ov, part: server }
---

A route planner tells you how long a trip takes, and a rain forecast when you will get wet. This app puts the two together for Amsterdam. It plans your trip by bike, by public transport and by a mix of both, and works out how long each would leave you in the rain.

Each option gets a score in minutes. Time in the rain counts extra, heavy rain more than drizzle, and the lowest score wins. The app is in TypeScript and the server in Python, and the routes come from OpenTripPlanner. It assumes that you leave now and checks the rain only where you start.
