import requests
import json
import base64
import os
from typing import Optional, Dict, Any

class SafeVision:
    def __init__(self, api_key: str, base_url: str = "http://127.0.0.1:8008"):
        self.api_key = api_key
        self.base_url = base_url.rstrip('/')
        self.session = requests.Session()
        self.session.headers.update({"X-API-Key": self.api_key})

    def scan(self, image_path: str) -> Dict[str, Any]:
        """
        Scans an image for moderation issues (gore, weapons, blood, NSFW).
        Returns a dictionary containing safety verdicts and bounding box coordinates.
        """
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"Image not found at path: {image_path}")
            
        url = f"{self.base_url}/api/v1/moderation/scan"
        
        with open(image_path, "rb") as f:
            files = {"file": (os.path.basename(image_path), f, "image/jpeg")}
            response = self.session.post(url, files=files)
            
        if response.status_code != 200:
            try:
                error_msg = response.json().get("detail", response.text)
            except Exception:
                error_msg = response.text
            raise Exception(f"SafeVision API Error ({response.status_code}): {error_msg}")
            
        return response.json()

    def censor(
        self, 
        image_path: str, 
        moderation_results: Optional[Dict[str, Any]] = None, 
        mode: str = "blur"
    ) -> bytes:
        """
        Applies censorship transformations (blur, pixelate, black_box) to visual violating zones.
        Returns raw bytes of the censored image.
        """
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"Image not found at path: {image_path}")
            
        if mode not in ["blur", "pixelate", "black_box"]:
            raise ValueError("Censor mode must be 'blur', 'pixelate', or 'black_box'.")
            
        url = f"{self.base_url}/api/v1/censor/apply"
        
        data = {"mode": mode}
        if moderation_results:
            data["moderation_results"] = json.dumps(moderation_results)
            
        with open(image_path, "rb") as f:
            files = {"file": (os.path.basename(image_path), f, "image/jpeg")}
            response = self.session.post(url, data=data, files=files)
            
        if response.status_code != 200:
            try:
                error_msg = response.json().get("detail", response.text)
            except Exception:
                error_msg = response.text
            raise Exception(f"SafeVision API Error ({response.status_code}): {error_msg}")
            
        resp_json = response.json()
        base64_data = resp_json.get("censored_image")
        
        if not base64_data or "," not in base64_data:
            raise Exception("Invalid image data returned by SafeVision server.")
            
        # Extract base64 payload from data uri: "data:image/jpeg;base64,..."
        raw_b64 = base64_data.split(",")[1]
        return base64.b64decode(raw_b64)
