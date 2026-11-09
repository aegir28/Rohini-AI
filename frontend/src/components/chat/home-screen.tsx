"use client";

import { ChatHome } from "./chat-home";

/**
 * Home, laid out like any chat product: the greeting and the one box to describe the concern, centred. Past reviews,
 * credits and Settings are in the left pane (the menu on a phone), so nothing here competes with the box.
 */
export function HomeScreen() {
  return <ChatHome />;
}
