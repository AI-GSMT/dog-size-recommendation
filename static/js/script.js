(function () {
    "use strict";

    var SLIDESHOW_INTERVAL_MS = 3000;

    function readableName(fileName) {
        var base = String(fileName).replace(/\.[^.]+$/, "");
        var words = base.replace(/[-_]+/g, " ").trim();
        if (!words) {
            return "Dog photo";
        }
        return words
            .split(/\s+/)
            .map(function (word) {
                return word.charAt(0).toUpperCase() + word.slice(1).toLowerCase();
            })
            .join(" ");
    }

    function parseImages(container) {
        try {
            var parsed = JSON.parse(container.dataset.images || "[]");
            return Array.isArray(parsed) ? parsed : [];
        } catch (error) {
            return [];
        }
    }

    function initSlideshow(container) {
        if (container.dataset.slideshowReady === "true") {
            return;
        }
        var images = parseImages(container);
        if (images.length === 0) {
            return;
        }
        container.dataset.slideshowReady = "true";

        var base = container.dataset.staticBase || "";
        var isBackground = container.classList.contains("slideshow-background");

        var elements = images.map(function (name, index) {
            var img = document.createElement("img");
            img.src = base + encodeURIComponent(name);
            img.alt = isBackground ? "" : readableName(name);
            img.decoding = "async";
            img.className = "slideshow-image";
            if (index === 0) {
                img.classList.add("active");
            }
            container.appendChild(img);
            return img;
        });

        if (elements.length < 2) {
            return;
        }

        var current = 0;
        window.setInterval(function () {
            elements[current].classList.remove("active");
            current = (current + 1) % elements.length;
            elements[current].classList.add("active");
        }, SLIDESHOW_INTERVAL_MS);
    }

    function initUploadForm() {
        var form = document.getElementById("uploadForm");
        if (!form) {
            return;
        }
        var dropArea = document.getElementById("dropArea");
        var fileInput = document.getElementById("image_file");
        var fileNameDisplay = document.getElementById("file-name-display");
        var selectFileBtn = document.getElementById("selectFileBtn");
        var loadingMessage = document.getElementById("loadingMessage");

        if (!dropArea || !fileInput || !fileNameDisplay || !selectFileBtn) {
            return;
        }

        function updateFileName(filename) {
            fileNameDisplay.textContent = filename ? "Selected: " + filename : "";
        }

        ["dragenter", "dragover"].forEach(function (eventName) {
            dropArea.addEventListener(eventName, function () {
                dropArea.classList.add("highlight");
            }, false);
        });
        ["dragleave", "drop"].forEach(function (eventName) {
            dropArea.addEventListener(eventName, function () {
                dropArea.classList.remove("highlight");
            }, false);
        });
        ["dragenter", "dragover", "dragleave", "drop"].forEach(function (eventName) {
            dropArea.addEventListener(eventName, function (event) {
                event.preventDefault();
                event.stopPropagation();
            }, false);
        });

        dropArea.addEventListener("drop", function (event) {
            var files = event.dataTransfer ? event.dataTransfer.files : null;
            if (files && files.length > 0) {
                fileInput.files = files;
                updateFileName(files[0].name);
            }
        });

        fileInput.addEventListener("change", function () {
            updateFileName(fileInput.files && fileInput.files.length > 0 ? fileInput.files[0].name : "");
        });

        dropArea.addEventListener("click", function (event) {
            if (event.target !== selectFileBtn) {
                fileInput.click();
            }
        });
        selectFileBtn.addEventListener("click", function (event) {
            event.stopPropagation();
            fileInput.click();
        });

        form.addEventListener("submit", function (event) {
            if (!fileInput.files || fileInput.files.length === 0) {
                event.preventDefault();
                window.alert("Please select a file first.");
                return;
            }
            if (loadingMessage) {
                loadingMessage.classList.remove("hidden");
            }
        });
    }

    document.addEventListener("DOMContentLoaded", function () {
        document.querySelectorAll("[data-slideshow]").forEach(initSlideshow);
        initUploadForm();
    });
})();
