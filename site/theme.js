// Runs before the page is drawn, so a chosen light or dark theme doesn't flash the other one first.
"use strict";
try {
  const theme = localStorage.getItem("dodo-theme");
  if (theme === "light" || theme === "dark") document.documentElement.dataset.theme = theme;
} catch (e) {
  // Storage blocked: the theme follows the system.
}
