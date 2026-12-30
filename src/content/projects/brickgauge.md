---
name: brickgauge
line: Measures a brick wall from a photo
photo: A piece of brick wall with a printed sheet taped to it
place: 2
code:
  - { repo: brickgauge }
---

Hold a printed sheet flat on the wall and take a photo. The program finds the bricks, measures the joints between them and marks the ones that differ from the rest. It is written in Python with OpenCV. So far it is tested on simulated walls and on photos of real ones, and not yet against a wall measured by hand.
