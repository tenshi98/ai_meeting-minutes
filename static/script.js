/**
 * @file Lógica de la interfaz de AI Meeting Minutes Generator.
 */

"use strict";

const textForm = document.getElementById("text-form");
const audioForm = document.getElementById("audio-form");
const output = document.getElementById("output");
const submitButton = document.getElementById("submit-button");
const audioButton = document.getElementById("audio-button");

function setOutput(text) {
    output.textContent = text;
}

function showError(message) {
    output.textContent = "Error: " + message;
}

async function readError(response) {
    const data = await response.json().catch(() => ({}));
    return data.detail || "Failed to process the request.";
}

async function sendForm(form, button, url, render) {
    button.disabled = true;
    setOutput("Procesando...");
    try {
        const response = await fetch(url, { method: "POST", body: new FormData(form) });
        if (!response.ok) {
            showError(await readError(response));
            return;
        }
        render(await response.json());
    } catch (error) {
        showError("Failed to process the request.");
    } finally {
        button.disabled = false;
    }
}

textForm.addEventListener("submit", (event) => {
    event.preventDefault();
    sendForm(textForm, submitButton, "/meeting_minutes/", (data) => setOutput(data.minutes));
});

audioForm.addEventListener("submit", (event) => {
    event.preventDefault();
    sendForm(audioForm, audioButton, "/meeting_minutes/audio/", (data) => {
        setOutput("Transcripción:\n" + data.transcript + "\n\nMinutas:\n" + data.minutes);
    });
});
