import DOMPurify from "dompurify";
import { fileHref, isWebUrl, sameOrigin } from "./links";

const FORBID_TAGS = [
  "style", "script", "form", "input", "button", "textarea", "select", "iframe", "frame", "object",
  "embed", "video", "audio", "source", "track", "picture", "link", "meta", "base", "svg", "math",
];
const FORBID_ATTR = ["style", "class", "id", "name", "srcset", "background", "ping", "poster", "usemap"];

const isSceleFile = (url: string, base: string) => sameOrigin(url, base) && url.includes("/pluginfile.php/");

function absolute(value: string, base: string): string {
  try {
    return new URL(value, `${base}/`).href;
  } catch {
    return "";
  }
}

export function sanitize(html: string, base: string): string {
  const purifier = DOMPurify(window);
  purifier.addHook("afterSanitizeAttributes", (node) => {
    if (node.tagName === "A") {
      const raw = node.getAttribute("href");
      if (!raw) return;
      const url = absolute(raw, base);
      if (isSceleFile(url, base)) node.setAttribute("href", fileHref(url));
      else if (isWebUrl(url) || url.startsWith("mailto:")) node.setAttribute("href", url);
      else return node.removeAttribute("href");
      node.setAttribute("target", "_blank");
      node.setAttribute("rel", "noopener noreferrer");
    }
    if (node.tagName === "AREA") node.removeAttribute("href");
    if (node.tagName === "IMG") {
      const raw = node.getAttribute("src") ?? "";
      if (raw.startsWith("data:image/")) return;
      const url = absolute(raw, base);
      if (isSceleFile(url, base)) return node.setAttribute("src", fileHref(url));
      const link = node.ownerDocument.createElement("a");
      link.textContent = `External image: ${node.getAttribute("alt") || "open"}`;
      if (isWebUrl(url)) {
        link.setAttribute("href", url);
        link.setAttribute("target", "_blank");
        link.setAttribute("rel", "noopener noreferrer");
      }
      node.replaceWith(link);
    }
  });
  return purifier.sanitize(html, { FORBID_TAGS, FORBID_ATTR, ALLOW_DATA_ATTR: false });
}
