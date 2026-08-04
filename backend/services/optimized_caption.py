import os
import torch
from pathlib import Path
from PIL import Image
from functools import lru_cache

_model_loaded = False
_processor = None
_model = None
_device = None

def _load_model():
    global _model_loaded, _processor, _model, _device
    try:
        from transformers import BlipProcessor, BlipForConditionalGeneration
        
        # Use GPU if available
        _device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        
        token = os.getenv('HF_TOKEN')
        _processor = BlipProcessor.from_pretrained(
            "Salesforce/blip-image-captioning-base", 
            token=token
        )
        _model = BlipForConditionalGeneration.from_pretrained(
            "Salesforce/blip-image-captioning-base", 
            token=token,
            torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32
        ).to(_device)
        
        # Enable eval mode for inference
        _model.eval()
        _model_loaded = True
    except Exception:
        _model_loaded = False

@lru_cache(maxsize=100)
def _get_fallback_caption(filename: str) -> str:
    """Cached fallback captions based on filename"""
    name = filename.lower()
    if any(k in name for k in ["pothole", "road", "broken"]):
        return "A damaged road with a pothole"
    if any(k in name for k in ["garbage", "trash", "dump"]):
        return "Piled up garbage and litter"
    if any(k in name for k in ["water", "leak", "pipe"]):
        return "Water leakage from a pipe"
    if any(k in name for k in ["wire", "electric", "cable"]):
        return "Damaged electric wire hanging"
    if any(k in name for k in ["fire", "smoke"]):
        return "Smoke or fire visible"
    if any(k in name for k in ["parking", "car", "vehicle"]):
        return "Vehicle parked illegally blocking the road"
    if any(k in name for k in ["animal", "dead"]):
        return "Dead animal on the roadside"
    if any(k in name for k in ["tree", "fallen", "branch"]):
        return "Fallen tree blocking the road"
    return "A civic issue captured in the image"

def generate_caption(image_path: str) -> str:
    """Generate optimized image caption using BLIP with performance enhancements."""
    if not _model_loaded:
        try:
            _load_model()
        except Exception:
            pass

    if _model_loaded and _processor and _model:
        try:
            # Optimize image loading
            image = Image.open(image_path).convert("RGB")
            
            # Resize for faster processing while maintaining quality
            if image.size[0] > 512 or image.size[1] > 512:
                image.thumbnail((512, 512), Image.Resampling.LANCZOS)
            
            inputs = _processor(images=image, return_tensors="pt").to(_device)
            
            with torch.no_grad():
                out = _model.generate(
                    **inputs,
                    max_new_tokens=15,  # Shorter for speed
                    num_beams=3,        # Reduced beams for speed
                    do_sample=False,
                    early_stopping=True
                )
            
            caption = _processor.decode(out[0], skip_special_tokens=True)
            return caption
            
        except Exception:
            pass

    # Use cached fallback
    return _get_fallback_caption(Path(image_path).stem)