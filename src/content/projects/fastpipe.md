---
name: fastpipe
line: Makes coding agents cheaper to run
photo: A blue pipe with bolted flanges, in the shape of the letter f
place: 7
code:
  - { repo: fastpipe }
---

Coding agents send the same long texts to the model again and again. This proxy turns them into images, which cost fewer tokens than the words. The method comes from pxpipe by teamchong, and fastpipe is my faster fork of it, with a service that starts with one command. In TypeScript.
