document.addEventListener('DOMContentLoaded', function() {
    // Display selected filename for the file input
    const fileInput = document.getElementById('image_file');
    const fileNameDisplay = document.getElementById('file-name-display');

    if (fileInput && fileNameDisplay) {
        fileInput.addEventListener('change', function() {
            if (fileInput.files.length > 0) {
                fileNameDisplay.textContent = fileInput.files[0].name;
            } else {
                fileNameDisplay.textContent = ''; // Clear if no file selected
            }
        });
    }

    // Add any other simple frontend interactions here
});