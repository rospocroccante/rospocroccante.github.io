# My website

Every project on it is an object, built in Blender and lit in the same grey studio. The object goes all the way round
with the pointer, and on a phone it turns as the page scrolls. Boids is the exception: it is the flock on the home page.

![The home page: a flock of birds over clay hills in the last light](public/preview.jpg)

## Run it

It needs Node 22.23.4 or later. The tests also open the pages in Google Chrome.

```bash
npm install
npm run dev      # http://localhost:4321
npm test         # opens every page on a desktop and on a phone
npm run build    # type check, then the pages in dist/
```

A push to `main` runs the tests, builds the pages and publishes them on GitHub Pages.

## Add a project

1. Write `src/content/projects/<id>.md`. The fields are described in [content.config.ts](src/content.config.ts). The page
   also shows the README of the repository, or some lines of its code. They are fetched from GitHub in each build.
2. Build its object in `studio/<id>.py`, a scene for [Blender](https://www.blender.org) 5.1.
   [studio.py](studio/studio.py) has the room, the lights and the camera, and [lurkd.py](studio/lurkd.py) is a short
   example.
3. Take the photograph with `npm run photos -- <id>`. That gives one large picture in `src/assets/photos`, and in
   `public/turns` the film of the object, with a picture for each degree. It takes about ten minutes and needs
   [ffmpeg](https://ffmpeg.org).

While you work on an object, look at a small picture of it:

```bash
cd studio
./blend.sh lurkd.py out=look.png scale=0.4 samples=64
```

The scenes need a Mac: they render on its graphics card, and two of them write with fonts that come with macOS. Blender
is expected in `/Applications`. Set `BLENDER` to the path of the program when it is somewhere else.

## The CV

`public/cv.bin` holds the CV, encrypted. The right squares of the check on the page are its key, so the file opens for
people and stays closed for a program that only reads the page. A program that tries every answer gets in, so the CV
holds nothing secret. `npm run cv -- <folder>` makes it from a folder outside this repository.
[cv.mjs](tools/cv.mjs) says what has to be in there.

## Licence

The code and the pictures of the objects are under the MIT licence, see [LICENSE](LICENSE). The logo is not included.

- The hills are a photograph by Sabryardore,
  [Calanchi di Aliano al tramonto](https://commons.wikimedia.org/wiki/File:Calanchi_di_Aliano_al_tramonto.jpg), under
  [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). `src/assets/aliano.jpg` is a smaller copy, and
  `public/preview.jpg` is made from it. Both keep that licence.
- The typeface is [Host Grotesk](https://github.com/Element-Type/HostGrotesk), under the
  [SIL Open Font License](public/fonts/LICENSE.txt).
- The brick wall uses textures from [Poly Haven](https://polyhaven.com), in the public domain (CC0). The scene fetches
  them the first time.
- The map of Amsterdam is drawn from open data of the Dutch land registry, in the public domain.
  [studio/pictures/amsterdam.py](studio/pictures/amsterdam.py) names the sets.
