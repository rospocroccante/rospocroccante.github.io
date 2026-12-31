---
name: HEVM
line: A robot vacuum without its maker’s cloud
photo: A white robot vacuum
place: 3
code:
  - { repo: HEVM }
---

The software that comes with this Xiaomi robot vacuum goes through the company's servers. I installed Valetudo on the robot, a free program that stands in for those servers, and made a web page for the robot on my computer. There I drive it from the keyboard, watch its map grow and make it say what I type.

The robot also has a secret key to prove to another robot who it is. The shaking that its motion sensor measures while it cleans goes into that key, mixed with random numbers from the computer. The project is in Python and JavaScript. The key stays on the computer, and the other robot is only simulated.
