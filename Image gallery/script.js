function addImageFromURL() {
  const urlInput = document.getElementById("image-url");
  const imageUrl = urlInput.value.trim();
  const gallery = document.getElementById("gallery");

  if (imageUrl !== "") {
    const img = document.createElement("img");
    img.src = imageUrl;
    img.alt = "User added image";
    gallery.appendChild(img);
    urlInput.value = "";
  } else {
    alert("Please enter a valid image URL.");
  }
}

function addImageFromFile() {
  const fileInput = document.getElementById("upload");
  const file = fileInput.files[0];
  const gallery = document.getElementById("gallery");

  if (file && file.type.startsWith("image/")) {
    const reader = new FileReader();

    reader.onload = function (e) {
      const img = document.createElement("img");
      img.src = e.target.result;
      img.alt = "Uploaded Image";
      gallery.appendChild(img);
    };

    reader.readAsDataURL(file);
    fileInput.value = ""; // reset input
  } else {
    alert("Please select a valid image file.");
  }
}
