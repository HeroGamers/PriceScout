// Limit downloads to pictures that are actually entering the viewport.
export function thumbnail(key) {
  return (node) => {
    node.removeAttribute("src");
    node.removeAttribute("data-loaded");
    const src = "/api/v1/photos/" + encodeURIComponent(key);
    if (!window.IntersectionObserver) {
      node.src = src;
      return;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          observer.disconnect();
          node.src = src;
        }
      },
      { rootMargin: "40px" },
    );
    observer.observe(node);
    return () => observer.disconnect();
  };
}
