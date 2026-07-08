/* static/js/main.js
   Project-level JavaScript — loaded before </body> via base.html extra_js block or directly.
   Add custom scripts here as features grow.
*/

// Example: activate all Bootstrap tooltips on the page
document.addEventListener('DOMContentLoaded', () => {
  // Bootstrap tooltips
  const tooltipTriggerList = Array.from(
    document.querySelectorAll('[data-bs-toggle="tooltip"]')
  );
  tooltipTriggerList.forEach((el) => new bootstrap.Tooltip(el));

  // Bootstrap popovers
  const popoverTriggerList = Array.from(
    document.querySelectorAll('[data-bs-toggle="popover"]')
  );
  popoverTriggerList.forEach((el) => new bootstrap.Popover(el));
});
