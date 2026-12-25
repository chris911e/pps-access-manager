/** Leaves the current page. In its own file so that tests can replace it. */
export function goTo(url: string): void {
  window.location.assign(url);
}
