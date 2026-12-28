"""One instance per model per process. Serialize forward passes while Grad-CAM hooks exist."""
import base64
import io
import math
import threading
import time
from pathlib import Path

import torch

from backend.model_utils import compute_gradcam_overlay_base64, load_checkpoint_model
from backend.preprocessing import (IMAGENET_MEAN, IMAGENET_STD, INPUT_SIZE,
                                   decode_and_validate_image, preprocess_pil_image, validate_upload_metadata)

ADVICE = {
    "etat_normal": "Aucune anomalie visible selon le modèle. Maintenez le contrôle visuel.",
    "defaut_superficiel": "Une irrégularité de surface est possible. Vérifiez son étendue et la tolérance applicable.",
    "defaut_critique": "Une fissure ou une cassure est possible. Isolez la pièce pour un contrôle humain.",
}


class Predictor:
    def __init__(self, path, mapping, device):
        self.model, meta = load_checkpoint_model(path, device)
        if (meta["class_names"] != mapping["class_names"] or
                meta["normalization_mean"] != IMAGENET_MEAN or
                meta["normalization_std"] != IMAGENET_STD or
                tuple(meta["input_size"]) != INPUT_SIZE):
            raise ValueError("Checkpoint incompatible avec le prétraitement ou les classes")
        self.device, self.mapping, self.meta = device, mapping, meta
        self.lock = threading.Lock()
        self.temperature = 1.0
        self.calibration_applied = False

    def set_temperature(self, value):
        value = float(value)
        if not math.isfinite(value) or not .25 <= value <= 8.:
            raise ValueError("Température de calibration invalide")
        self.temperature = value
        self.calibration_applied = True

    def classify(self, tensor, image=None):
        """Keep inference and optional Grad-CAM atomic for each shared model."""
        names = self.meta["class_names"]
        arch = self.meta["architecture"]
        with self.lock:
            tensor = tensor.to(self.device)
            t0 = time.perf_counter()
            with torch.no_grad():
                probs = (self.model(tensor) / self.temperature).softmax(1)[0].cpu().tolist()
            duration = (time.perf_counter() - t0) * 1000
            order = sorted(range(len(names)), key=probs.__getitem__, reverse=True)
            overlay = compute_gradcam_overlay_base64(
                self.model, arch, tensor, image, order[0]) if image is not None else None
        top = [dict(class_name=names[i], display_name=self.mapping["display_names"][names[i]],
                    probability=round(probs[i], 6), probability_percent=round(100 * probs[i], 2))
               for i in order]
        return top, round(duration, 3), overlay

    def predict(self, data, filename, mime, explain, store):
        start = time.perf_counter()
        validate_upload_metadata(filename, mime)
        image = decode_and_validate_image(data, filename, mime)
        tensor = preprocess_pil_image(image)
        width, height = image.size
        image.thumbnail((1600, 1600))
        top, duration, overlay = self.classify(tensor, image if explain else None)
        arch = self.meta["architecture"]
        best = top[0]
        label = best["class_name"]
        message = (
            f"Le modèle classe cette pièce en « {best['display_name']} » avec une confiance de "
            f"{str(best['probability_percent']).replace('.', ',')} %. {ADVICE[label]} "
            "Ce résultat doit être interprété en tenant compte des limites du modèle."
        )
        if self.calibration_applied:
            message += " Score calibré par température sur validation ; non garanti sur de nouveaux lots."
        else:
            message += " Score softmax non calibré."
        if best["probability"] < 0.85:
            message += " Confiance limitée (< 85 %), une seconde lecture est recommandée."
        # Persist a portable, metadata-free preview, including for TIFF uploads.
        image_info = dict(filename=Path(filename).name[:240], width=width,
                          height=height, original_size_bytes=len(data))
        preview = io.BytesIO()
        image.save(preview, format="PNG")
        result = dict(predicted_class=label, predicted_label=best["display_name"],
                      severity=self.mapping["severity_levels"][label],
                      confidence=best["probability"], confidence_percent=best["probability_percent"],
                      top_3=top, probabilities={t["class_name"]: t["probability"] for t in top},
                      inference_time_ms=duration,
                      total_processing_time_ms=round((time.perf_counter() - start) * 1000, 3),
                      message=message, ai_disclaimer="Prédiction par IA à valider par un opérateur.",
                      image_info=image_info, gradcam_base64=overlay)
        return store.save(result, preview.getvalue(),
                          base64.b64decode(overlay) if overlay else None, arch)


def compare_image(predictors, data, filename, mime):
    """Both networks receive the same tensor. No prediction or feedback is persisted."""
    validate_upload_metadata(filename, mime)
    image = decode_and_validate_image(data, filename, mime)
    tensor = preprocess_pil_image(image)
    results = {}
    for predictor in predictors:
        top, duration, _ = predictor.classify(tensor)
        results[predictor.meta["architecture"]] = dict(
            top_3=top, inference_time_ms=duration, predicted_class=top[0]["class_name"],
            confidence=top[0]["probability"])
    return results
