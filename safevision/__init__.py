import requests
import json
import base64
import os
from typing import Optional, Dict, Any

__version__ = "1.0.0"
__all__ = ["SafeVision"]


class SafeVision:
    """
    Official Python client for the SafeVision content moderation API.

    Args:
        api_key (str): Your SafeVision API key (starts with sv_live_).
        base_url (str): Base URL of the SafeVision API server.
                        Defaults to https://safevision.guardextech.com
    """

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://safevision.guardextech.com",
    ):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()
        self.session.headers.update({
            "X-API-Key": self.api_key,
            "User-Agent": f"safevision-python/{__version__}",
        })

    # ──────────────────────────────────────────────────────────────────────
    # scan
    # ──────────────────────────────────────────────────────────────────────

    def scan(self, image_path: str) -> Dict[str, Any]:
        """
        Scan an image for moderation violations.

        Detects: NSFW / nudity, gore, weapons, blood & injury.

        Args:
            image_path (str): Absolute or relative path to the image file.

        Returns:
            dict: API response containing ``safe`` (bool), ``categories``
                  (list of detected classes with bounding boxes), and
                  ``latency_ms`` (float).

        Raises:
            FileNotFoundError: If the image file does not exist.
            Exception: If the API returns a non-200 status code.

        Example::

            result = sv.scan("photo.jpg")
            print(result["safe"])          # True / False
            print(result["categories"])    # list of detections
            print(result["latency_ms"])    # inference time
        """
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"Image not found: {image_path}")

        url = f"{self.base_url}/api/v1/moderation/scan"

        with open(image_path, "rb") as f:
            files = {"file": (os.path.basename(image_path), f, "image/jpeg")}
            response = self.session.post(url, files=files)

        self._raise_for_status(response)
        return response.json()

    # ──────────────────────────────────────────────────────────────────────
    # censor
    # ──────────────────────────────────────────────────────────────────────

    def censor(
        self,
        image_path: str,
        moderation_results: Optional[Dict[str, Any]] = None,
        mode: str = "blur",
    ) -> bytes:
        """
        Apply a censorship filter to flagged regions of an image.

        Args:
            image_path (str): Path to the original image.
            moderation_results (dict, optional): Output of a previous
                :meth:`scan` call. If omitted, the server will re-scan
                the image automatically.
            mode (str): Censorship mode — ``"blur"``, ``"pixelate"``,
                        or ``"black_box"``. Defaults to ``"blur"``.

        Returns:
            bytes: Raw bytes of the censored JPEG image.

        Raises:
            FileNotFoundError: If the image file does not exist.
            ValueError: If ``mode`` is not a supported value.
            Exception: If the API returns a non-200 status code.

        Example::

            censored = sv.censor("photo.jpg", result, mode="pixelate")
            with open("out.jpg", "wb") as f:
                f.write(censored)
        """
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"Image not found: {image_path}")

        valid_modes = ("blur", "pixelate", "black_box")
        if mode not in valid_modes:
            raise ValueError(f"mode must be one of {valid_modes}, got '{mode}'")

        url = f"{self.base_url}/api/v1/censor/apply"

        data = {"mode": mode}
        if moderation_results:
            data["moderation_results"] = json.dumps(moderation_results)

        with open(image_path, "rb") as f:
            files = {"file": (os.path.basename(image_path), f, "image/jpeg")}
            response = self.session.post(url, data=data, files=files)

        self._raise_for_status(response)

        resp_json = response.json()
        base64_data = resp_json.get("censored_image", "")

        if not base64_data or "," not in base64_data:
            raise Exception("Invalid image data in API response.")

        raw_b64 = base64_data.split(",", 1)[1]
        return base64.b64decode(raw_b64)

    # ──────────────────────────────────────────────────────────────────────
    # helpers
    # ──────────────────────────────────────────────────────────────────────

    def _raise_for_status(self, response: requests.Response) -> None:
        if response.status_code != 200:
            try:
                detail = response.json().get("detail", response.text)
            except Exception:
                detail = response.text
            raise Exception(
                f"SafeVision API error {response.status_code}: {detail}"
            )
