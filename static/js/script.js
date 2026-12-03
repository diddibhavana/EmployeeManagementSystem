/* Client-side interactions for Employee Management System */

document.addEventListener("DOMContentLoaded", function () {
    // Mobile sidebar drawer toggle
    const sidebar = document.getElementById("adminSidebar");
    const backdrop = document.getElementById("sidebarBackdrop");
    const toggleBtn = document.getElementById("sidebarToggleBtn");

    function closeSidebar() {
        if (sidebar) sidebar.classList.remove("show");
        if (backdrop) backdrop.classList.remove("show");
    }

    if (toggleBtn && sidebar) {
        toggleBtn.addEventListener("click", function () {
            sidebar.classList.toggle("show");
            if (backdrop) backdrop.classList.toggle("show");
        });
    }

    if (backdrop) {
        backdrop.addEventListener("click", closeSidebar);
    }

    // Delete confirmation modal wiring
    const deleteModalEl = document.getElementById("deleteConfirmModal");
    if (deleteModalEl) {
        const deleteForm = document.getElementById("deleteEmployeeForm");
        const employeeNameTarget = document.getElementById("deleteEmployeeName");
        const employeeIdTarget = document.getElementById("deleteEmployeeId");

        deleteModalEl.addEventListener("show.bs.modal", function (event) {
            const triggerBtn = event.relatedTarget;
            if (!triggerBtn) return;

            const deleteUrl = triggerBtn.getAttribute("data-delete-url");
            const empName = triggerBtn.getAttribute("data-employee-name");
            const empId = triggerBtn.getAttribute("data-employee-id");

            if (deleteForm && deleteUrl) {
                deleteForm.setAttribute("action", deleteUrl);
            }
            if (employeeNameTarget) {
                employeeNameTarget.textContent = empName || "this employee";
            }
            if (employeeIdTarget) {
                employeeIdTarget.textContent = empId ? `#${empId}` : "";
            }
        });
    }

    // Auto-dismiss non-error flash alerts after 5 seconds
    const alerts = document.querySelectorAll(".alert[data-auto-dismiss='true']");
    alerts.forEach(function (alertEl) {
        setTimeout(function () {
            const bsAlert = bootstrap.Alert.getOrCreateInstance(alertEl);
            bsAlert.close();
        }, 5000);
    });
});
