const form = document.querySelector("form");
const question = document.querySelector("#question");
const language = document.querySelector("#language");
const submit = document.querySelector("button");
const statusPanel = document.querySelector("[role=status]");
const answer = document.querySelector("#answer");
const citation = document.querySelector("#citation");

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  submit.disabled = true;
  citation.hidden = true;
  citation.textContent = "";
  statusPanel.hidden = false;
  answer.textContent = "Checking the visitor FAQ…";
  try {
    const response = await fetch(new URL("questions", window.location.href), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question: question.value, language: language.value }),
    });
    if (!response.ok) throw new Error("Request failed");
    const result = await response.json();
    answer.textContent = result.answer;
    if (result.citation) {
      citation.textContent = "Source: " + result.citation;
      citation.hidden = false;
    }
  } catch {
    answer.textContent = "The demo couldn't answer right now. Please try again.";
  } finally {
    submit.disabled = false;
    question.focus();
  }
});
