"""
Free Image Generation Client
Supports multiple free image generation APIs
"""

import os
import requests
from typing import Optional, Dict, Any, List
from dotenv import load_dotenv
import base64
import io
from PIL import Image

# Load environment variables
load_dotenv()


class FreeImageClient:
    """Client for free image generation APIs"""
    
    # Style keywords to enhance prompts
    STYLE_KEYWORDS = {
        'oil_painting': ['oil painting', 'hand-painted', 'canvas texture', 'brush strokes', 'artistic style'],
        'watercolor': ['watercolor painting', 'watercolor art', 'painted with watercolors'],
        'acrylic': ['acrylic painting', 'acrylic on canvas'],
        'digital_art': ['digital art', 'digital painting'],
        'sketch': ['pencil sketch', 'hand-drawn sketch', 'line art'],
        'coloring_book': [
            'coloring book page style',
            'black and white line art',
            'monochrome',
            'simple black outline drawing',
            'no color',
            'no shading',
            'clean line art',
            'thick black lines',
            'white background',
            'suitable for coloring',
            'children coloring book',
            'bold outlines',
            'no gradients',
            'no shadows',
            'simple shapes',
            'easy to color'
        ],
        'photorealistic': ['photorealistic', 'highly detailed photograph'],
        'cartoon': ['cartoon style', 'animated style'],
        'anime': ['anime style', 'manga style'],
        'impressionist': ['impressionist painting', 'impressionist style'],
        'abstract': ['abstract art', 'abstract painting'],
    }
    
    def __init__(self, provider: str = "huggingface", api_key: Optional[str] = None):
        """
        Initialize the free image generation client
        
        Args:
            provider: Provider to use ('huggingface', 'replicate', 'stability')
            api_key: API key if required (some providers need it)
        """
        self.provider = provider.lower()
        
        if self.provider == "huggingface":
            self.api_key = api_key or os.getenv('HUGGINGFACE_API_KEY')
            self.base_url = "https://api-inference.huggingface.co/models"
            # Try multiple free models - start with most likely to work
            self.model = "runwayml/stable-diffusion-v1-5"  # Most stable free model
            # Extensive fallback models if primary fails
            self.fallback_models = [
                "CompVis/stable-diffusion-v1-4",
                "stabilityai/stable-diffusion-2-1-base",
                "stabilityai/stable-diffusion-2-1",
                "stabilityai/stable-diffusion-xl-base-1.0",
                "black-forest-labs/FLUX.1-dev",
                "stabilityai/sdxl-turbo",
                "segmind/Segmind-Stable-Diffusion-1B",
                "playgroundai/playground-v2-1024px-aesthetic",
                "SG161222/Realistic_Vision_V5.1_noVAE"
            ]
        elif self.provider == "replicate":
            self.api_key = api_key or os.getenv('REPLICATE_API_TOKEN')
            self.base_url = "https://api.replicate.com/v1"
            self.model = "stability-ai/sdxl:39ed52f2a78e934b3ba6e2a89f5b1c712de7dfea535525255b1aa35c5565e08b"
            self.fallback_models = []
        elif self.provider == "stability":
            self.api_key = api_key or os.getenv('STABILITY_API_KEY')
            self.base_url = "https://api.stability.ai/v2beta"
            # Support newer models: sd3, stable-image-ultra, or older sd-xl
            self.model = os.getenv('STABILITY_MODEL', 'sd3')  # Default to sd3
            self.fallback_models = ['stable-image-ultra', 'stable-diffusion-xl-1024-v1-0']
        else:
            raise ValueError(f"Unknown provider: {provider}. Choose from: huggingface, replicate, stability")
        
        if self.api_key:
            if self.provider == "huggingface":
                self.headers = {"Authorization": f"Bearer {self.api_key}"}
            elif self.provider == "replicate":
                self.headers = {"Authorization": f"Token {self.api_key}"}
            elif self.provider == "stability":
                self.headers = {"Authorization": f"Bearer {self.api_key}"}
        else:
            # Hugging Face works without API key for some models (rate limited)
            if self.provider == "huggingface":
                self.headers = {}
            else:
                print(f"Warning: No API key provided for {provider}. Some features may not work.")
                self.headers = {}
    
    def _enhance_prompt(self, prompt: str, style: Optional[str] = None) -> str:
        """Enhance prompt with style keywords"""
        if not style:
            return prompt
        
        style_lower = style.lower().replace(' ', '_')
        prompt_lower = prompt.lower()
        
        # Check if style is already mentioned
        for keyword in self.STYLE_KEYWORDS.get(style_lower, []):
            if keyword.lower() in prompt_lower:
                if style_lower == 'coloring_book' and 'black and white' not in prompt_lower and 'monochrome' not in prompt_lower:
                    return f"{prompt}, black and white"
                return prompt
        
        # Add style keywords
        if style_lower in self.STYLE_KEYWORDS:
            if style_lower == 'coloring_book':
                # Use more comprehensive coloring book keywords for best results
                # Emphasize white background multiple times for better results
                style_text = ', '.join([
                    'coloring book page style',
                    'pure white background',
                    'white background',
                    'solid white background',
                    'black and white line art',
                    'monochrome',
                    'simple black outline drawing',
                    'no color',
                    'no shading',
                    'clean line art',
                    'thick black lines',
                    'bold outlines',
                    'no gradients',
                    'no shadows',
                    'white paper background'
                ])
            else:
                style_text = ', '.join(self.STYLE_KEYWORDS[style_lower][:3])
            enhanced = f"{prompt}, {style_text}"
        else:
            enhanced = f"{prompt}, {style} style"
        
        return enhanced
    
    def generate_image(
        self,
        prompt: str,
        style: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """Generate an image using the selected provider"""
        enhanced_prompt = self._enhance_prompt(prompt, style)
        
        if self.provider == "huggingface":
            return self._generate_huggingface(enhanced_prompt, **kwargs)
        elif self.provider == "replicate":
            return self._generate_replicate(enhanced_prompt, **kwargs)
        elif self.provider == "stability":
            return self._generate_stability(enhanced_prompt, **kwargs)
    
    def _generate_huggingface(self, prompt: str, **kwargs) -> Dict[str, Any]:
        """Generate image using Hugging Face Inference API"""
        # Try the primary model first, then fallback models
        models_to_try = [self.model] + getattr(self, 'fallback_models', [])
        
        last_error = None
        for idx, model in enumerate(models_to_try):
            try:
                url = f"{self.base_url}/{model}"
                
                # Simplified payload - some models don't support parameters
                payload = {"inputs": prompt}
                
                # Try with parameters first
                try:
                    payload_with_params = {
                        "inputs": prompt,
                        "parameters": {
                            "num_inference_steps": kwargs.get('steps', 30),
                            "guidance_scale": kwargs.get('guidance_scale', 7.5),
                        }
                    }
                    response = requests.post(url, headers=self.headers, json=payload_with_params, timeout=120)
                except:
                    # Fallback to simple payload
                    response = requests.post(url, headers=self.headers, json=payload, timeout=120)
                
                if response.status_code == 503:
                    # Model is loading, wait and retry
                    import time
                    wait_time = 20 if idx == 0 else 10  # Wait longer for first model
                    print(f"Model {model} is loading, waiting {wait_time}s...")
                    time.sleep(wait_time)
                    response = requests.post(url, headers=self.headers, json=payload, timeout=120)
                
                if response.status_code == 410:
                    # Model is gone, try next one
                    print(f"Model {model} is no longer available (410), trying next model...")
                    last_error = f"Model {model} is no longer available"
                    continue
                
                if response.status_code == 429:
                    # Rate limited - wait and retry
                    import time
                    print(f"Rate limited for {model}, waiting 30s...")
                    time.sleep(30)
                    response = requests.post(url, headers=self.headers, json=payload, timeout=120)
                
                response.raise_for_status()
                
                # Check if response is JSON error
                try:
                    error_data = response.json()
                    if 'error' in error_data:
                        error_msg = error_data['error']
                        # Some errors are recoverable
                        if 'loading' in error_msg.lower() or '503' in str(error_data):
                            import time
                            print(f"Model {model} still loading, waiting 20s...")
                            time.sleep(20)
                            response = requests.post(url, headers=self.headers, json=payload, timeout=120)
                            response.raise_for_status()
                        else:
                            print(f"Model {model} error: {error_msg}, trying next model...")
                            last_error = error_msg
                            continue
                except:
                    pass  # Not JSON, assume it's image data
                
                # Check content type
                content_type = response.headers.get('content-type', '')
                if 'application/json' in content_type:
                    # Might be an error response
                    try:
                        error_data = response.json()
                        if 'error' in error_data:
                            last_error = error_data['error']
                            continue
                    except:
                        pass
                
                # Hugging Face returns image bytes directly
                image_bytes = response.content
                
                # Verify it's actually image data
                if len(image_bytes) < 100:  # Too small to be an image
                    try:
                        error_data = response.json()
                        last_error = error_data.get('error', 'Invalid response')
                        continue
                    except:
                        last_error = 'Invalid response: too small'
                        continue
                
                # Update self.model to the working model
                self.model = model
                print(f"✓ Successfully used model: {model}")
                
                return {
                    'data': [{
                        'b64_json': base64.b64encode(image_bytes).decode('utf-8')
                    }]
                }
            except requests.exceptions.HTTPError as e:
                status_code = e.response.status_code if e.response else None
                if status_code == 410:
                    print(f"Model {model} is gone (410), trying next model...")
                    last_error = f"Model {model} is no longer available"
                    continue
                elif status_code == 503:
                    import time
                    print(f"Model {model} unavailable (503), trying next model...")
                    last_error = f"Model {model} unavailable"
                    continue
                else:
                    print(f"HTTP error for {model}: {e}, trying next model...")
                    last_error = str(e)
                    continue
            except Exception as e:
                print(f"Error with {model}: {e}, trying next model...")
                last_error = str(e)
                continue
        
        # If all models failed, provide helpful error message
        error_msg = (
            f"All {len(models_to_try)} Hugging Face models failed. Last error: {last_error}\n\n"
            f"💡 Solutions:\n"
            f"1. Get a FREE Hugging Face API key: https://huggingface.co/settings/tokens\n"
            f"   Then add to .env: HUGGINGFACE_API_KEY=your_key_here\n\n"
            f"2. Try Replicate (free tier): https://replicate.com/account/api-tokens\n"
            f"   Add to .env: REPLICATE_API_TOKEN=your_token_here\n"
            f"   Set: IMAGE_PROVIDER=replicate\n\n"
            f"3. Try Stability AI (free credits): https://platform.stability.ai/\n"
            f"   Add to .env: STABILITY_API_KEY=your_key_here\n"
            f"   Set: IMAGE_PROVIDER=stability"
        )
        raise Exception(error_msg)
    
    def _generate_replicate(self, prompt: str, **kwargs) -> Dict[str, Any]:
        """Generate image using Replicate API"""
        if not self.api_key:
            raise ValueError("Replicate requires an API key. Get one at https://replicate.com/account/api-tokens")
        
        url = f"{self.base_url}/predictions"
        
        payload = {
            "version": self.model.split(':')[1] if ':' in self.model else None,
            "input": {
                "prompt": prompt,
                "num_outputs": 1,
                "num_inference_steps": kwargs.get('steps', 50),
                "guidance_scale": kwargs.get('guidance_scale', 7.5),
            }
        }
        
        # Create prediction
        response = requests.post(url, headers=self.headers, json=payload, timeout=30)
        response.raise_for_status()
        prediction = response.json()
        
        # Poll for completion
        import time
        while prediction['status'] not in ['succeeded', 'failed', 'canceled']:
            time.sleep(1)
            response = requests.get(
                f"{self.base_url}/predictions/{prediction['id']}",
                headers=self.headers
            )
            prediction = response.json()
        
        if prediction['status'] == 'failed':
            raise Exception(f"Generation failed: {prediction.get('error', 'Unknown error')}")
        
        # Download image
        image_url = prediction['output'][0] if isinstance(prediction['output'], list) else prediction['output']
        img_response = requests.get(image_url)
        img_response.raise_for_status()
        image_bytes = img_response.content
        
        return {
            'data': [{
                'b64_json': base64.b64encode(image_bytes).decode('utf-8')
            }]
        }
    
    def _generate_stability(self, prompt: str, **kwargs) -> Dict[str, Any]:
        """Generate image using Stability AI API (supports sd3, stable-image-ultra, and sd-xl)"""
        if not self.api_key:
            raise ValueError("Stability AI requires an API key. Get one at https://platform.stability.ai/")
        
        # Try the primary model first, then fallback models
        models_to_try = [self.model] + getattr(self, 'fallback_models', [])
        
        last_error = None
        for model in models_to_try:
            try:
                # Newer models (sd3, stable-image-ultra) use v2beta endpoint
                if model in ['sd3', 'stable-image-ultra']:
                    url = f"{self.base_url}/stable-image/generate/core"
                    
                    payload = {
                        "prompt": prompt,
                        "output_format": kwargs.get('output_format', 'png'),
                        "aspect_ratio": kwargs.get('aspect_ratio', '1:1'),
                        "model": model,
                    }
                    
                    # Add optional parameters
                    if kwargs.get('seed'):
                        payload['seed'] = kwargs['seed']
                    if kwargs.get('mode'):
                        payload['mode'] = kwargs['mode']
                    
                else:
                    # Older SD-XL models use v1 endpoint
                    url = f"https://api.stability.ai/v1/generation/{model}/text-to-image"
                    
                    payload = {
                        "text_prompts": [{"text": prompt}],
                        "cfg_scale": kwargs.get('guidance_scale', 7),
                        "steps": kwargs.get('steps', 30),
                        "width": kwargs.get('width', 1024),
                        "height": kwargs.get('height', 1024),
                    }
                
                response = requests.post(url, headers=self.headers, json=payload, timeout=120)
                
                if response.status_code == 429:
                    # Rate limited - wait and retry
                    import time
                    print(f"Rate limited, waiting 30s...")
                    time.sleep(30)
                    response = requests.post(url, headers=self.headers, json=payload, timeout=120)
                
                response.raise_for_status()
                result = response.json()
                
                # Handle different response formats
                if model in ['sd3', 'stable-image-ultra']:
                    # Newer API (v2beta) can return different formats
                    if 'image' in result:
                        # Direct base64 image string
                        image_b64 = result['image']
                    elif isinstance(result, list) and len(result) > 0:
                        # Array format
                        if 'base64' in result[0]:
                            image_b64 = result[0]['base64']
                        elif 'image' in result[0]:
                            image_b64 = result[0]['image']
                        else:
                            raise ValueError(f"Unexpected array format: {result[0]}")
                    elif 'artifacts' in result and len(result['artifacts']) > 0:
                        # Artifacts array format
                        artifact = result['artifacts'][0]
                        image_b64 = artifact.get('base64') or artifact.get('image')
                        if not image_b64:
                            raise ValueError(f"Artifact missing image data: {artifact}")
                    else:
                        # Try to find any base64-like data
                        import json
                        result_str = json.dumps(result)
                        raise ValueError(f"Unexpected response format. Response keys: {list(result.keys()) if isinstance(result, dict) else 'not a dict'}")
                else:
                    # Older SD-XL format
                    image_b64 = result['artifacts'][0]['base64']
                
                # Update self.model to the working model
                self.model = model
                print(f"✓ Successfully used Stability AI model: {model}")
                
                return {
                    'data': [{
                        'b64_json': image_b64
                    }]
                }
                
            except requests.exceptions.HTTPError as e:
                status_code = e.response.status_code if e.response else None
                if status_code == 404:
                    print(f"Model {model} not found, trying next model...")
                    last_error = f"Model {model} not found"
                    continue
                elif status_code == 429:
                    import time
                    print(f"Rate limited for {model}, waiting 30s...")
                    time.sleep(30)
                    continue
                else:
                    print(f"HTTP error for {model}: {e}, trying next model...")
                    last_error = str(e)
                    continue
            except Exception as e:
                print(f"Error with {model}: {e}, trying next model...")
                last_error = str(e)
                continue
        
        # If all models failed
        error_msg = (
            f"All Stability AI models failed. Last error: {last_error}\n\n"
            f"Please check:\n"
            f"1. Your API key is valid: https://platform.stability.ai/\n"
            f"2. You have credits available\n"
            f"3. The model name is correct (sd3, stable-image-ultra, or stable-diffusion-xl-1024-v1-0)"
        )
        raise Exception(error_msg)
    
    def _ensure_white_background(self, image: Image.Image) -> Image.Image:
        """Ensure the background is pure white by converting near-white pixels to white"""
        import numpy as np
        
        # Convert to RGB if needed
        if image.mode != 'RGB':
            image = image.convert('RGB')
        
        # Convert to numpy array
        img_array = np.array(image)
        
        # Define white threshold (pixels brighter than this will become pure white)
        # Using a threshold of 240 (out of 255) to catch near-white backgrounds
        white_threshold = 240
        
        # Create a mask for near-white pixels (all RGB channels above threshold)
        white_mask = (img_array[:, :, 0] > white_threshold) & \
                     (img_array[:, :, 1] > white_threshold) & \
                     (img_array[:, :, 2] > white_threshold)
        
        # Set near-white pixels to pure white (255, 255, 255)
        img_array[white_mask] = [255, 255, 255]
        
        # Convert back to PIL Image
        return Image.fromarray(img_array)
    
    def generate_and_save(
        self,
        prompt: str,
        output_path: str = "generated_image.png",
        style: Optional[str] = None,
        remove_watermark: bool = False,  # Not needed for free APIs
        **kwargs
    ) -> str:
        """Generate and save an image"""
        result = self.generate_image(prompt, style=style, **kwargs)
        
        # Handle base64 image data
        if isinstance(result, dict) and 'data' in result and isinstance(result['data'], list):
            if len(result['data']) > 0 and 'b64_json' in result['data'][0]:
                image_data = result['data'][0]['b64_json']
                image_bytes = base64.b64decode(image_data)
                image = Image.open(io.BytesIO(image_bytes))
                
                # Ensure white background for coloring book style
                if style and style.lower() == 'coloring_book':
                    image = self._ensure_white_background(image)
                
                os.makedirs(os.path.dirname(output_path) if os.path.dirname(output_path) else '.', exist_ok=True)
                image.save(output_path, quality=95)
                return output_path
        
        raise ValueError(f"Unexpected API response format: {result}")
    
    def generate_multiple(
        self,
        prompt: str,
        count: int = 10,
        output_dir: str = "generated_images",
        style: Optional[str] = None,
        **kwargs
    ) -> List[str]:
        """Generate multiple images"""
        import os
        from pathlib import Path
        
        os.makedirs(output_dir, exist_ok=True)
        saved_paths = []
        
        for i in range(count):
            try:
                output_path = os.path.join(output_dir, f"image_{i+1:03d}.png")
                print(f"Generating image {i+1}/{count}...")
                
                image_path = self.generate_and_save(
                    prompt=prompt,
                    output_path=output_path,
                    style=style,
                    **kwargs
                )
                
                saved_paths.append(image_path)
                print(f"✓ Saved: {image_path}")
                
            except Exception as e:
                print(f"✗ Error generating image {i+1}: {str(e)}")
        
        return saved_paths

