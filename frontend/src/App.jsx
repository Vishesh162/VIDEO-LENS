import { MotionConfig } from "motion/react";
import Home from "./pages/Home.jsx";
import Workspace from "./pages/Workspace.jsx";
import Youtube from "./pages/Youtube.jsx";
import Privacy from "./pages/Privacy.jsx";
import NotFound from "./pages/NotFound.jsx";
import { routes } from "./pages/routes.js";

// Normal links load each page directly, including query strings and anchor links.
const pages = {
  "/": Home,
  "/workspace/": Workspace,
  "/youtube/": Youtube,
  "/privacy/": Privacy,
};

export default function App() {
  const path = window.location.pathname.replace(/\/?$/, "/");
  const Page = pages[path] || NotFound;
  const metadata = routes[path];
  document.title = metadata?.title || "Video Lens";
  if (metadata)
    document.querySelector('meta[name="description"]').content =
      metadata.description;

  return (
    <MotionConfig
      reducedMotion="user"
      transition={{ type: "spring", bounce: 0, visualDuration: 0.24 }}
    >
      <Page />
    </MotionConfig>
  );
}
