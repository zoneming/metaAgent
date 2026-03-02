import React from "react";
import { createRoot } from "react-dom/client";

import { ChatApp } from "./chat/ChatApp";
import { createWsClient } from "./protocol/wsClient";

const root = document.getElementById("root");
if (!root) {
  throw new Error("Missing #root element");
}

const transport = createWsClient();

createRoot(root).render(
  <React.StrictMode>
    <ChatApp transport={transport} />
  </React.StrictMode>
);
