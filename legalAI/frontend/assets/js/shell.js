const appPages = [
  ["Dashboard", "/dashboard"],
  ["My Documents", "/documents"],
  ["Legal Assistant", "/upload"],
  ["Document Analysis", "/summary"],
  ["Risk Assessment", "/flags"],
  ["Compare Documents", "/compare"],
];

const currentPath = window.location.pathname;
const activePath = currentPath === "/" ? "/dashboard" : currentPath;
const main = document.querySelector("main");

function makeNavigationLink(label, href, activePath) {
  const link = document.createElement("a");
  link.href = href;
  link.textContent = label;
  if (href === activePath) {
    link.classList.add("active");
    link.setAttribute("aria-current", "page");
  }
  return link;
}

async function signOut(button) {
  button.disabled = true;
  button.textContent = "Signing out…";
  try {
    const response = await fetch("/api/auth/logout", { method: "POST" });
    if (!response.ok) throw new Error("Sign out failed.");
    window.location.assign("/login");
  } catch {
    button.disabled = false;
    button.textContent = "Sign out";
  }
}

if (main) {
  document.querySelector("header.nav")?.remove();

  const shell = document.createElement("div");
  shell.className = "app-shell";

  const sidebar = document.createElement("aside");
  sidebar.className = "app-sidebar";
  sidebar.innerHTML = '<a class="app-brand" href="/dashboard"><span class="brand-mark">§</span><span>Legal AI<small>CONTRACT INTELLIGENCE</small></span></a>';

  const sideNav = document.createElement("nav");
  sideNav.className = "app-nav";
  sideNav.setAttribute("aria-label", "Main navigation");
  const glyphs = ["▦", "▤", "⌕", "≡", "◇", "⇄"];

  appPages.forEach(([label, href], index) => {
    const link = makeNavigationLink(label, href, activePath);
    link.innerHTML = `<span class="nav-glyph" aria-hidden="true">${glyphs[index]}</span>${label}`;
    sideNav.append(link);
  });

  const footer = document.createElement("div");
  footer.className = "sidebar-foot";
  footer.innerHTML = '<span class="secure-dot"></span><span>Private workspace<small>Your documents stay yours</small></span>';
  sidebar.append(sideNav, footer);

  const area = document.createElement("div");
  area.className = "app-area";

  const topbar = document.createElement("header");
  topbar.className = "topbar";
  const currentLabel = appPages.find((page) => page[1] === activePath)?.[0] || "Dashboard";
  topbar.innerHTML = `<div class="topbar-context"><span>Workspace</span><span class="topbar-slash">/</span><span class="topbar-current">${currentLabel}</span></div><div class="topbar-tools"><span class="active-document"><span class="secure-dot"></span>No active document</span><label class="search-box"><span aria-hidden="true">⌕</span><input type="search" placeholder="Search document names…" aria-label="Search document names"><kbd>Ctrl K</kbd></label><div class="account-wrap"><button class="account-button" type="button" aria-label="Account menu" aria-expanded="false">Account <span>⌄</span></button><div class="account-menu" hidden><button type="button">Sign out</button></div></div></div>`;

  const mobileNav = document.createElement("nav");
  mobileNav.className = "mobile-nav";
  mobileNav.setAttribute("aria-label", "Main navigation");
  appPages.forEach(([label, href]) => mobileNav.append(makeNavigationLink(label, href, activePath)));

  area.append(topbar, main, mobileNav);
  shell.append(sidebar, area);
  document.body.append(shell);

  const searchInput = topbar.querySelector("input[type='search']");
  document.addEventListener("keydown", (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
      event.preventDefault();
      searchInput.focus();
    }
  });
  searchInput.addEventListener("input", () => {
    const searchTerm = searchInput.value.toLowerCase();
    document.querySelectorAll("[data-document-name]").forEach((row) => {
      row.hidden = !row.dataset.documentName.toLowerCase().includes(searchTerm);
    });
  });

  const accountButton = topbar.querySelector(".account-button");
  const accountMenu = topbar.querySelector(".account-menu");
  accountButton.addEventListener("click", () => {
    accountMenu.hidden = !accountMenu.hidden;
    accountButton.setAttribute("aria-expanded", String(!accountMenu.hidden));
  });
  accountMenu.querySelector("button").addEventListener("click", (event) => signOut(event.currentTarget));

}
