document.addEventListener("DOMContentLoaded", function () {
  // Mobile sidebar toggle
  const sidebar = document.getElementById("cemsSidebar");
  const sidebarToggle = document.getElementById("sidebarToggleBtn");
  const backdrop = document.getElementById("sidebarBackdrop");

  if (sidebar && sidebarToggle && backdrop) {
    const toggleSidebar = () => {
      sidebar.classList.toggle("show");
      backdrop.classList.toggle("show");
    };
    sidebarToggle.addEventListener("click", toggleSidebar);
    backdrop.addEventListener("click", toggleSidebar);
  }

  // Confirmation dialogs for destructive or critical actions
  document.querySelectorAll("form[data-confirm], button[data-confirm], a[data-confirm]").forEach((el) => {
    const message = el.getAttribute("data-confirm");
    if (el.tagName === "FORM") {
      el.addEventListener("submit", function (e) {
        if (!window.confirm(message)) {
          e.preventDefault();
        }
      });
    } else {
      el.addEventListener("click", function (e) {
        if (!window.confirm(message)) {
          e.preventDefault();
        }
      });
    }
  });

  // Live client-side table search filter
  document.querySelectorAll("[data-table-search]").forEach((input) => {
    const targetSelector = input.getAttribute("data-table-search");
    const table = document.querySelector(targetSelector);
    if (!table) return;

    input.addEventListener("input", function () {
      const term = input.value.trim().toLowerCase();
      const rows = table.querySelectorAll("tbody tr");
      rows.forEach((row) => {
        const text = row.textContent.toLowerCase();
        row.style.display = text.includes(term) ? "" : "none";
      });
    });
  });

  // Auto-dismiss non-error alerts after 6 seconds
  setTimeout(() => {
    document.querySelectorAll(".alert.auto-dismiss").forEach((alertEl) => {
      const bsAlert = bootstrap.Alert.getOrCreateInstance(alertEl);
      bsAlert.close();
    });
  }, 6000);
});
