/** Go to a page of the app from a place that has no navigate function; the router listens for popstate. */
export function openAppPath(path) {
  window.history.pushState({}, '', path)
  window.dispatchEvent(new PopStateEvent('popstate'))
}
