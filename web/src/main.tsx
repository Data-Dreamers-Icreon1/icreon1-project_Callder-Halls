// The look, in this order (BUILD-SPEC 2): the tokens, the typefaces, the page's ground, the frame, the shared
// components, the data pictures, the movement. A page's own sheet is imported by the page.
import "./styles/tokens.css";
import "./styles/fonts.css";
import "./styles/base.css";
import "./styles/frame.css";
import "./styles/components.css";
import "./styles/pictures.css";
import "./styles/motion.css";

import { QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { RouterProvider } from "react-router/dom";

import { router } from "./App";
import { makeClient } from "./session";
import { startTheme } from "./theme";

// before anything is drawn: the person's own choice of theme, or what Python wrote on the page
startTheme();

const client = makeClient();

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={client}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  </StrictMode>,
);
