// The page's own width, for the code that picks a layout by it (`DESIGN.md` "The layout organisation").
// The sheets say it with `@container page (...)`; this is the same measure and the same two steps, so
// the script and the sheet never disagree: the content box of `#view` (the container `page` of
// `css/shell.css`), the sidebar, the collapsed strip and the bottom menu already taken out.
//   STACK  760px  a page this narrow or narrower stacks its columns and hides its secondary detail
//   WIDE   960px  a page this narrow or narrower puts a side column (the PR column) above or below
export const STACK = 760;
export const WIDE = 960;

export function pageWidth() {
  const view = document.getElementById('view');
  if (!view) return Infinity;
  const style = getComputedStyle(view);
  return view.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
}

// Whether the page is `px` wide or narrower.
export const pageNarrow = (px) => pageWidth() <= px;

// Calls `callback` whenever the page's box changes size (not more than once a frame); the caller
// compares with what it drew, as a layout picked by width is drawn at one moment and the page may
// have had another width then. Returns the function that stops it.
export function onPageResize(callback) {
  const view = document.getElementById('view');
  if (!view || typeof ResizeObserver === 'undefined') return () => {};
  const observer = new ResizeObserver(callback);
  observer.observe(view);
  return () => observer.disconnect();
}
