const authForm = document.getElementById("authForm");
const authStatus = document.getElementById("authStatus");

if (authForm && authStatus) {
  const mode = authForm.dataset.mode;
  const query = new URLSearchParams(window.location.search);

  if (mode === "login" && query.get("registered") === "1") {
    authStatus.textContent = "Account created. You can sign in now.";
    authStatus.classList.add("ok");
  }

  const password = document.getElementById("password");
  const toggle = authForm.querySelector(".password-toggle");
  toggle?.addEventListener("click", () => {
    const visible = password.type === "password";
    password.type = visible ? "text" : "password";
    toggle.textContent = visible ? "Hide" : "Show";
    toggle.setAttribute("aria-label", visible ? "Hide password" : "Show password");
  });

  authForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const submitButton = authForm.querySelector("button[type='submit']");
    const formData = new FormData(authForm);
    const payload = {
      email: String(formData.get("email") || ""),
      password: String(formData.get("password") || ""),
    };

    submitButton.disabled = true;
    submitButton.classList.add("loading");
    authStatus.className = "status";
    authStatus.textContent = mode === "register" ? "Creating your account..." : "Signing in...";

    try {
      const response = await fetch("/api/auth/" + mode, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const result = await response.json();

      if (!response.ok) {
        throw new Error(result.detail || "Something went wrong. Please try again.");
      }

      if (mode === "register") {
        window.location.assign("/login?registered=1");
      } else {
        window.location.assign("/");
      }
    } catch (error) {
      authStatus.classList.add("err");
      authStatus.textContent = error.message || "Could not connect to the server.";
      submitButton.disabled = false;
      submitButton.classList.remove("loading");
    }
  });
}
