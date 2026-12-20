const researchForm = document.querySelector("#research-form");
const statusMessage = document.querySelector("#analysis-status");

if (researchForm && statusMessage) {
  researchForm.addEventListener("submit", (event) => {
    event.preventDefault();
    statusMessage.textContent =
      "Analysis functionality is not yet connected. Your idea has not been submitted.";
  });
}
