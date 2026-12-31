---
name: fastpipe
line: Makes coding agents cheaper to run
photo: A blue pipe with bolted flanges, in the shape of the letter f
place: 7
code:
  - { repo: fastpipe }
---

With every message an AI agent sends its model the same long texts, such as its instructions and the older conversation, and you pay each time. fastpipe sits in between and turns them into images, which cost less than the words.

An image is charged by its size, however much text it holds. File paths and numbers are easy to misread there, so the most important ones go along as text. Not every model reads images well, so by default only a short list of models gets them. The method comes from pxpipe by teamchong. fastpipe is my fork of it. The first request takes less time, and it starts as a service with one command. In TypeScript.
