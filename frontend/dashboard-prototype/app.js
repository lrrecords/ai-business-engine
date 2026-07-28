const toast = document.getElementById('toast');
const ideaForm = document.getElementById('ideaForm');

function showToast(message) {
  toast.textContent = message;
  toast.classList.add('show');
  setTimeout(() => toast.classList.remove('show'), 2200);
}

ideaForm.addEventListener('submit', (event) => {
  event.preventDefault();
  const formData = new FormData(ideaForm);
  const title = formData.get('title');
  const businessId = formData.get('businessId');
  const priority = formData.get('priority');

  // Prototype behavior for handover. Frontend builder will wire this to intake API.
  showToast(`Idea queued: ${title} (${businessId}, ${priority})`);
  ideaForm.reset();
});
