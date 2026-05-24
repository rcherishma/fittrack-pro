const authText = {
  signup: {
    title: "Create Account",
    subtitle: "Start tracking workouts, goals, and progress in one professional workspace.",
  },
  signin: {
    title: "Sign In",
    subtitle: "Welcome back. Continue building your fitness progress with FitTrack Pro.",
  },
};

const targetButtons = document.querySelectorAll("[data-auth-target]");
const navButtons = document.querySelectorAll(".auth-nav-button[data-auth-target]");
const authViews = document.querySelectorAll("[data-auth-view]");
const authTitle = document.querySelector("#auth-title");
const authSubtitle = document.querySelector("#auth-subtitle");

function setAuthView(target) {
  authViews.forEach((view) => {
    view.classList.toggle("active", view.dataset.authView === target);
  });

  navButtons.forEach((button) => {
    const isActive = button.dataset.authTarget === target;
    button.classList.toggle("active", isActive);
  });

  authTitle.textContent = authText[target].title;
  authSubtitle.textContent = authText[target].subtitle;
}

targetButtons.forEach((button) => {
  button.addEventListener("click", () => {
    setAuthView(button.dataset.authTarget);
    document.querySelector("#auth").scrollIntoView({ behavior: "smooth", block: "center" });
  });
});

document.querySelector('[data-auth-view="signup"]').addEventListener("submit", (event) => {
  const form = event.currentTarget;
  const password = form.querySelector('input[name="password"]').value;
  const confirmPassword = form.querySelector('input[name="confirm_password"]').value;

  if (password !== confirmPassword) {
    event.preventDefault();
    form.querySelector('input[name="confirm_password"]').setCustomValidity("Passwords do not match.");
    form.reportValidity();
  }
});

document.querySelector('input[name="confirm_password"]').addEventListener("input", (event) => {
  event.currentTarget.setCustomValidity("");
});

document.querySelectorAll("form[data-confirm]").forEach((form) => {
  form.addEventListener("submit", (event) => {
    if (!window.confirm(form.dataset.confirm)) {
      event.preventDefault();
    }
  });
});
