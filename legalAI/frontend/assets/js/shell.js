const appPages = [
  ["Dashboard", "/dashboard"],
  ["Contract Q&A", "/upload"],
  ["Documents", "/documents"],
  ["Compare versions", "/compare"],
  ["Clause library", "/clauses"],
];
const currentPath = window.location.pathname;
const activePath = currentPath === "/" || currentPath === "/dashboard" ? "/dashboard" : ["/summary", "/flags"].includes(currentPath) ? "/upload" : currentPath;
const main = document.querySelector("main");
if (main) {
  document.querySelectorAll("header.nav").forEach((header) => header.remove());
  const shell = document.createElement("div");
  shell.className = "app-shell";
  const sidebar = document.createElement("aside");
  sidebar.className = "app-sidebar";
  const brand = document.createElement("div");
  brand.className = "app-brand";
  brand.innerHTML = "<strong>Legal AI</strong><strong class=\"app-brand-accent\">Assistant</strong><span>Contract intelligence</span>";
  const nav = document.createElement("nav");
  nav.className = "app-nav";
  for (const [label, href] of appPages) {
    const link = document.createElement("a");
    link.href = href;
    link.textContent = label;
    if (href === activePath) link.classList.add("active");
    nav.append(link);
  }
  const footer = document.createElement("p");
  footer.className = "app-footer";
  footer.textContent = "AI-assisted analysis, not legal advice.";
  const signOutButton = document.createElement("button");
  signOutButton.type = "button";
  signOutButton.className = "btn sign-out-btn";
  signOutButton.textContent = "Sign out";
  signOutButton.addEventListener("click", async () => {
    signOutButton.disabled = true;
    try {
      const response = await fetch("/api/auth/logout", { method: "POST" });
      if (!response.ok) throw new Error("Sign out failed.");
      window.location.assign("/login");
    } catch (error) {
      signOutButton.disabled = false;
      window.alert(error.message || "Could not sign out. Please try again.");
    }
  });
  sidebar.append(brand, nav, signOutButton, footer);
  const content = document.createElement("div");
  content.className = "app-main";
  main.parentNode.insertBefore(shell, main);
  shell.append(sidebar, content);
  content.append(main);
}



