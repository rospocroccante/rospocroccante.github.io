---
name: brickgauge
line: Measures a brick wall from a photo
photo: A piece of brick wall with a printed sheet taped to it
place: 2
code:
  - { repo: brickgauge }
---

Checking the mortar joints of a brick wall by hand means measuring them one at a time, and a single photo can show hundreds. Here you hold a printed sheet on the wall and take that photo. The program finds the bricks, measures the joints and marks the ones that differ from the rest.

The sheet gives the scale and the position of the camera. The program works out how the light fell, so that a shadow does not count as brick. It is written in Python with OpenCV. The joint widths are tested on simulated walls only. On photos of real walls I checked that it finds the bricks. No wall has been measured by hand yet.
