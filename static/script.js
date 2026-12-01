
function showAnswer(button) {
    const card = button.closest(".question-card");
    const answer = card.querySelector(".answer");

    if (answer.hidden) {
        answer.hidden = false;
        button.innerText = "Hide Answer";
    } else {
        answer.hidden = true;
        button.innerText = "View Answer";
    }
}