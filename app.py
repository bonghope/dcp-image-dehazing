"""Local Flask web application for single-image dehazing."""
import base64
import math

import cv2
import numpy as np
from flask import Flask, render_template, request

from dehaze import dehaze, sample_scene, suggest_parameters

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024
MAX_SIDE = 1400
DEFAULTS = {"size": 15, "strength": 0.95, "floor": 0.1}


def image_uri(image):
    ok, encoded = cv2.imencode(".png", image)
    if not ok:
        raise RuntimeError("PNG encoding failed")
    return "data:image/png;base64," + base64.b64encode(encoded).decode("ascii")


def read_upload(upload):
    try:
        image = cv2.imdecode(np.frombuffer(upload.read(), dtype=np.uint8), cv2.IMREAD_COLOR)
    except cv2.error as error:
        raise ValueError("Không đọc được ảnh. Hãy chọn tệp JPG, PNG hoặc WebP.") from error
    if image is None:
        raise ValueError("Không đọc được ảnh. Hãy chọn tệp JPG, PNG hoặc WebP.")
    height, width = image.shape[:2]
    if max(height, width) > MAX_SIDE:
        scale = MAX_SIDE / max(height, width)
        image = cv2.resize(image, (max(1, round(width * scale)), max(1, round(height * scale))),
                           interpolation=cv2.INTER_AREA)
    return image


def parameters():
    try:
        size = int(request.form.get("size", DEFAULTS["size"]))
        strength = float(request.form.get("strength", DEFAULTS["strength"]))
        floor = float(request.form.get("floor", DEFAULTS["floor"]))
    except ValueError as error:
        raise ValueError("Thông số phải là số.") from error
    if not (3 <= size <= 41 and size % 2 == 1 and 0 <= strength <= 1 and 0.01 <= floor <= 0.5):
        raise ValueError("Cửa sổ phải là số lẻ từ 3 đến 41, mức khử sương từ 0 đến 1 và ngưỡng truyền dẫn từ 0,01 đến 0,5.")
    return {"size": size, "strength": strength, "floor": floor}


def psnr(image, reference):
    mse = np.mean((image.astype(np.float32) - reference) ** 2)
    return "∞" if mse == 0 else f"{10 * math.log10(255 ** 2 / mse):.2f}"


@app.errorhandler(413)
def too_large(_):
    if request.endpoint == "suggest":
        return {"error": "Yêu cầu vượt giới hạn 16 MB."}, 413
    return render_template("index.html", params=DEFAULTS, error="Yêu cầu vượt giới hạn 16 MB."), 413


@app.post("/suggest")
def suggest():
    upload = request.files.get("image")
    if not upload or not upload.filename:
        return {"error": "Hãy chọn ảnh để phân tích."}, 400
    try:
        image = read_upload(upload)
    except ValueError as error:
        return {"error": str(error)}, 400
    params, notes = suggest_parameters(image)
    return {"params": params, "notes": notes}


@app.route("/", methods=["GET", "POST"])
def index():
    params = DEFAULTS
    try:
        params = parameters()
        upload = request.files.get("image")
        if request.form.get("action") == "upload":
            if not upload or not upload.filename:
                raise ValueError("Hãy chọn ảnh trước khi bấm Xử lý ảnh.")
            image, reference = read_upload(upload), None
        else:
            image, reference = sample_scene()
    except ValueError as error:
        return render_template("index.html", params=params, error=str(error)), 400

    result, air = dehaze(image, **params)
    images = {key: image_uri(value) for key, value in {"input": image, **result}.items()}
    scores = None
    if reference is not None:
        images["reference"] = image_uri(reference)
        scores = {key: psnr(value, reference)
                  for key, value in [("input", image), ("raw", result["raw"]), ("refined", result["refined"])]}
    return render_template("index.html", params=params, images=images, air=air, scores=scores)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
