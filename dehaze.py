"""Dark Channel Prior and grayscale guided filtering."""
import cv2
import numpy as np


def dark_channel(image, size):
    kernel = np.ones((size, size), np.uint8)
    return cv2.erode(image.min(axis=2), kernel, borderType=cv2.BORDER_REPLICATE)


def atmospheric_light(image, dark):
    flat_dark = dark.ravel()
    count = max(1, int(np.ceil(flat_dark.size * 0.001)))
    candidates = np.argpartition(flat_dark, flat_dark.size - count)[-count:]
    pixels = image.reshape(-1, 3)[candidates]
    return np.maximum(pixels[np.argmax(pixels.sum(axis=1))], 1 / 255)


def guided_filter(guide, signal, radius=24, epsilon=0.001):
    size = (2 * radius + 1,) * 2

    def mean(values):
        return cv2.boxFilter(values, -1, size, borderType=cv2.BORDER_REFLECT)

    guide_mean = mean(guide)
    signal_mean = mean(signal)
    variance = np.maximum(mean(guide * guide) - guide_mean ** 2, 0)
    covariance = mean(guide * signal) - guide_mean * signal_mean
    a = covariance / (variance + epsilon)
    b = signal_mean - a * guide_mean
    return np.clip(mean(a) * guide + mean(b), 0, 1)


def dehaze(image, size=15, strength=0.95, floor=0.1):
    normalized = image.astype(np.float32) / 255
    dark = dark_channel(normalized, size)
    light = atmospheric_light(normalized, dark)
    transmission = np.clip(1 - strength * dark_channel(normalized / light, size), 0, 1)
    guide = cv2.cvtColor(normalized, cv2.COLOR_BGR2GRAY)
    refined = guided_filter(guide, transmission)

    def recover(t):
        restored = (normalized - light) / np.maximum(t[:, :, None], floor) + light
        return np.uint8(np.rint(255 * np.clip(restored, 0, 1)))

    return {
        "dark": np.uint8(np.rint(dark * 255)),
        "raw_map": np.uint8(np.rint(transmission * 255)),
        "refined_map": np.uint8(np.rint(refined * 255)),
        "raw": recover(transmission),
        "refined": recover(refined),
    }, np.rint(light[::-1] * 255).astype(int).tolist()


def sample_scene():
    """Draw a reference scene and synthesize haze with a known transmission."""
    height, width = 420, 720
    sky = np.linspace(0, 1, height, dtype=np.float32)[:, None, None]
    top = np.array([171, 102, 40])
    bottom = np.array([228, 202, 142])
    clean = np.broadcast_to(top + sky * (bottom - top), (height, width, 3)).astype(np.uint8).copy()
    depth = np.full((height, width), 0.17, np.float32)

    def polygon(vertices, color, transmission):
        contour = np.array(vertices, np.int32)
        cv2.fillPoly(clean, [contour], color)
        cv2.fillPoly(depth, [contour], transmission)

    polygon([(0, 290), (105, 164), (167, 198), (246, 124), (330, 211),
             (428, 148), (543, 238), (615, 188), (719, 254), (719, 419), (0, 419)],
            (83, 72, 37), 0.31)
    polygon([(0, 319), (182, 272), (314, 296), (484, 255), (719, 303), (719, 419), (0, 419)],
            (54, 104, 36), 0.58)
    polygon([(235, 419), (487, 295), (503, 295), (393, 419)], (67, 80, 86), 0.69)
    polygon([(349, 323), (349, 254), (442, 254), (442, 323)], (76, 138, 212), 0.65)
    polygon([(334, 256), (388, 209), (459, 256)], (33, 47, 144), 0.65)
    polygon([(383, 323), (383, 277), (410, 277), (410, 323)], (28, 37, 52), 0.65)

    for x, y, radius, t in [(88, 301, 39, 0.75), (154, 312, 29, 0.78),
                            (574, 297, 31, 0.68), (661, 335, 52, 0.85)]:
        polygon([(x-5, y), (x+5, y), (x+8, y+radius), (x-8, y+radius)], (17, 44, 55), t)
        for dx, dy in [(-radius//3, -radius//2), (radius//3, -radius//2), (0, -radius)]:
            cv2.circle(clean, (x+dx, y+dy), radius//2, (31, 77, 10), -1)
            cv2.circle(depth, (x+dx, y+dy), radius//2, t, -1)

    light = np.array([235, 234, 225], np.float32)
    transmission = depth[:, :, None]
    hazy = np.uint8(np.rint(clean * transmission + light * (1 - transmission)))
    return hazy, clean


def suggest_parameters(image):
    """Estimate starting values from image statistics at a fixed analysis scale."""
    height, width = image.shape[:2]
    scale = min(1, 640 / max(height, width))
    preview = cv2.resize(image, (max(1, round(width * scale)), max(1, round(height * scale))),
                         interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(preview, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255
    hsv = cv2.cvtColor(preview, cv2.COLOR_BGR2HSV)
    saturation = hsv[:, :, 1] / 255
    upper = np.arange(gray.shape[0])[:, None] < gray.shape[0] * 0.45
    sky = upper & (gray > 0.67) & ((saturation < 0.27) | ((hsv[:, :, 0] >= 88) & (hsv[:, :, 0] <= 130)))
    sky_heavy = sky.mean() > 0.16

    scene = ~sky
    if not scene.any():
        scene = np.ones_like(sky)
    low, high = np.percentile(gray[scene], [10, 90])
    dark = dark_channel(preview.astype(np.float32) / 255, 9)
    haze_score = np.clip((np.median(dark[scene]) - 0.12) / 0.42, 0, 1)
    low_contrast = np.clip((0.58 - (high - low)) / 0.50, 0, 1)
    haze_score = float(0.7 * haze_score + 0.3 * low_contrast)

    smooth = cv2.GaussianBlur(gray, (0, 0), 1)
    smooth_edges = np.abs(cv2.Sobel(smooth, -1, 1, 0)) + np.abs(cv2.Sobel(smooth, -1, 0, 1))
    detailed = np.mean(smooth_edges[scene] > 0.25) > 0.16
    flat = smooth_edges < 0.06
    noisy = bool(flat.any() and np.median(np.abs(gray - smooth)[flat]) > 0.018)
    dark_scene = np.median(gray) < 0.36

    size = 9 if detailed else 15 if sky_heavy or haze_score < 0.6 else 21
    strength = round(0.67 + 0.30 * haze_score, 2)
    if sky_heavy or dark_scene or noisy:
        strength = min(strength, 0.85)
    floor = 0.35 if sky_heavy else 0.18 if dark_scene or noisy else 0.10

    notes = ["tín hiệu sương cao" if haze_score >= 0.6 else
             "tín hiệu sương vừa" if haze_score >= 0.35 else "tín hiệu sương thấp"]
    if sky_heavy:
        notes.append("vùng sáng giống bầu trời chiếm nhiều diện tích")
    if detailed:
        notes.append("nhiều biên và chi tiết")
    if dark_scene:
        notes.append("ảnh tối")
    if noisy:
        notes.append("có dấu hiệu nhiễu")
    return {"size": size, "strength": strength, "floor": floor}, notes
