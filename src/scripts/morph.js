/* The tile of a project grows into the picture of its page, and shrinks back on the way home.
   This runs before the first paint, so it is a plain script in the head. */
{
  /** The tile that leads to the other page, or else the large picture of this one. */
  const pair = (url) =>
    document.querySelector(`.tile[href="${new URL(url).pathname}"]`) ?? document.querySelector('.picture');

  /** A browser that does not tell which page is the other one fades from one to the next. */
  const name = async (transition, url) => {
    const picture = transition && url && pair(url);
    if (!picture) return;
    picture.style.viewTransitionName = 'picture';
    await transition.finished;
    picture.style.viewTransitionName = '';
  };

  addEventListener('pageswap', (event) => name(event.viewTransition, event.activation?.entry.url));
  addEventListener('pagereveal', (event) => name(event.viewTransition, window.navigation?.activation?.from?.url));
}
