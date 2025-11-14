"""
Grok Imagine API Client
A client for generating images using Grok Imagine API
"""

import os
import requests
from typing import Optional, Dict, Any, List
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


class GrokImagineClient:
    """Client for interacting with Grok Imagine API"""
    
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
    
    def __init__(self, api_key: Optional[str] = None, base_url: Optional[str] = None):
        """
        Initialize the Grok Imagine client
        
        Args:
            api_key: API key for authentication. If not provided, will try to load from XAI_API_KEY env var
            base_url: Base URL for the API. Defaults to https://api.x.ai
        """
        # Try XAI_API_KEY first, then fall back to GROK_API_KEY for backward compatibility
        self.api_key = api_key or os.getenv('XAI_API_KEY') or os.getenv('GROK_API_KEY')
        if not self.api_key:
            raise ValueError(
                "API key is required. Set XAI_API_KEY environment variable or pass api_key parameter.\n"
                "Get your API key from: https://console.x.ai/"
            )
        
        # Default to xAI's API base URL
        self.base_url = base_url or os.getenv('XAI_API_URL') or os.getenv('GROK_API_URL') or 'https://api.x.ai'
        
        self.headers = {
            'Authorization': f'Bearer {self.api_key}',
            'Content-Type': 'application/json'
        }
    
    def _enhance_prompt(self, prompt: str, style: Optional[str] = None) -> str:
        """
        Enhance prompt with style keywords to ensure correct artistic style
        
        Args:
            prompt: Original prompt
            style: Style keyword (e.g., 'oil_painting', 'watercolor', etc.)
        
        Returns:
            Enhanced prompt string
        """
        if not style:
            return prompt
        
        style_lower = style.lower().replace(' ', '_')
        
        # Check if style is already mentioned in prompt
        prompt_lower = prompt.lower()
        for keyword in self.STYLE_KEYWORDS.get(style_lower, []):
            if keyword.lower() in prompt_lower:
                # Style already mentioned, but for coloring_book, ensure black and white is emphasized
                if style_lower == 'coloring_book' and 'black and white' not in prompt_lower and 'monochrome' not in prompt_lower:
                    return f"{prompt}, black and white"
                return prompt
        
        # Add style keywords to prompt
        if style_lower in self.STYLE_KEYWORDS:
            # For coloring book, use comprehensive keywords for best results
            if style_lower == 'coloring_book':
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
                style_text = ', '.join(self.STYLE_KEYWORDS[style_lower][:3])  # Use first 3 keywords
            enhanced = f"{prompt}, {style_text}"
        else:
            # Custom style, add it directly
            enhanced = f"{prompt}, {style} style"
        
        return enhanced
    
    def generate_image(
        self,
        prompt: str,
        model: str = "grok-2-image",
        style: Optional[str] = None,
        aspect_ratio: Optional[str] = None,
        resolution: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Generate an image based on a text prompt using xAI's image generation API
        
        Args:
            prompt: Text description of the image to generate
            model: Model to use for image generation (default: "grok-2-image")
            style: Optional artistic style (e.g., 'oil_painting', 'watercolor', 'sketch', etc.)
            aspect_ratio: Optional aspect ratio (e.g., '16:9', '1:1', '9:16')
            resolution: Optional resolution (e.g., '1080p', '4k')
            **kwargs: Additional parameters to pass to the API
        
        Returns:
            Dictionary containing the API response with image URL or data
        
        Raises:
            requests.exceptions.RequestException: If the API request fails
        """
        # Enhance prompt with style keywords
        enhanced_prompt = self._enhance_prompt(prompt, style)
        
        endpoint = f"{self.base_url}/v1/images/generations"
        
        data = {
            'model': model,
            'prompt': enhanced_prompt,
            **kwargs
        }
        
        if aspect_ratio:
            data['aspect_ratio'] = aspect_ratio
        if resolution:
            data['resolution'] = resolution
        
        try:
            response = requests.post(endpoint, headers=self.headers, json=data, timeout=60)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.ConnectionError as e:
            error_msg = (
                f"Failed to connect to API endpoint: {endpoint}\n"
                f"Error: {str(e)}\n\n"
                f"This usually means:\n"
                f"1. The API endpoint URL is incorrect. Please check the xAI/Grok Imagine API documentation.\n"
                f"2. You may need to set GROK_API_URL environment variable with the correct endpoint.\n"
                f"3. Check your internet connection.\n\n"
                f"Current endpoint: {self.base_url}"
            )
            raise Exception(error_msg) from e
        except requests.exceptions.RequestException as e:
            error_msg = f"Failed to generate image: {str(e)}"
            if hasattr(e, 'response') and e.response is not None:
                error_msg += f"\nResponse: {e.response.text}"
            error_msg += f"\nEndpoint: {endpoint}"
            raise Exception(error_msg) from e
    
    def remove_watermark(self, image_path: str, output_path: Optional[str] = None) -> str:
        """
        Remove watermark from an image using image processing
        Attempts to remove watermarks typically found in corners or bottom of images
        
        Args:
            image_path: Path to the image file
            output_path: Optional output path (defaults to overwriting original)
        
        Returns:
            Path to the processed image
        """
        from PIL import Image, ImageFilter, ImageEnhance
        import numpy as np
        
        if output_path is None:
            output_path = image_path
        
        try:
            # Open the image
            img = Image.open(image_path)
            width, height = img.size
            
            # Convert to RGB if necessary
            if img.mode != 'RGB':
                img = img.convert('RGB')
            
            # Convert to numpy array for processing
            img_array = np.array(img)
            
            # Watermarks are typically in:
            # 1. Bottom-right corner (most common)
            # 2. Bottom-center
            # 3. Bottom-left corner
            # 4. Top corners (less common)
            
            # Define watermark regions to process
            watermark_regions = [
                # Bottom-right corner (most common)
                {
                    'x_start': int(width * 0.75),
                    'x_end': width,
                    'y_start': int(height * 0.85),
                    'y_end': height
                },
                # Bottom-left corner
                {
                    'x_start': 0,
                    'x_end': int(width * 0.25),
                    'y_start': int(height * 0.85),
                    'y_end': height
                },
                # Bottom center
                {
                    'x_start': int(width * 0.3),
                    'x_end': int(width * 0.7),
                    'y_start': int(height * 0.9),
                    'y_end': height
                }
            ]
            
            # Process each watermark region
            for region in watermark_regions:
                x_start, x_end = region['x_start'], region['x_end']
                y_start, y_end = region['y_start'], region['y_end']
                
                region_width = x_end - x_start
                region_height = y_end - y_start
                
                if region_width > 0 and region_height > 0:
                    # Find a source region above/beside the watermark to copy from
                    # Try to get content from above the watermark area
                    source_y_start = max(0, y_start - region_height * 2)
                    source_y_end = y_start
                    source_x_start = x_start
                    source_x_end = x_end
                    
                    if source_y_end > source_y_start:
                        # Copy content from above
                        source_region = img_array[source_y_start:source_y_end, source_x_start:source_x_end]
                        
                        if source_region.size > 0:
                            # Resize source to match watermark region
                            source_img = Image.fromarray(source_region)
                            source_img = source_img.resize((region_width, region_height), Image.LANCZOS)
                            source_array = np.array(source_img)
                            
                            # Replace watermark region with source content
                            img_array[y_start:y_end, x_start:x_end] = source_array
            
            # Save the processed image
            result_img = Image.fromarray(img_array)
            result_img.save(output_path, quality=95)
            
            return output_path
            
        except Exception as e:
            # If watermark removal fails, return original image path
            print(f"Warning: Could not remove watermark: {str(e)}")
            return image_path
    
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
    
    def download_image(self, image_url: str, save_path: str, remove_watermark: bool = True) -> str:
        """
        Download an image from a URL and save it locally
        
        Args:
            image_url: URL of the image to download
            save_path: Local path where to save the image
        
        Returns:
            Path to the saved image file
        """
        try:
            response = requests.get(image_url, timeout=30)
            response.raise_for_status()
            
            os.makedirs(os.path.dirname(save_path) if os.path.dirname(save_path) else '.', exist_ok=True)
            
            with open(save_path, 'wb') as f:
                f.write(response.content)
            
            return save_path
        except requests.exceptions.RequestException as e:
            raise Exception(f"Failed to download image: {str(e)}") from e
    
    def generate_and_save(
        self,
        prompt: str,
        output_path: str = "generated_image.png",
        model: str = "grok-2-image",
        style: Optional[str] = None,
        aspect_ratio: Optional[str] = None,
        resolution: Optional[str] = None,
        remove_watermark: bool = True,
        **kwargs
    ) -> str:
        """
        Generate an image and save it locally in one step
        
        Args:
            prompt: Text description of the image to generate
            output_path: Path where to save the generated image
            model: Model to use for image generation (default: "grok-2-image")
            style: Optional artistic style (e.g., 'oil_painting', 'watercolor', 'sketch', etc.)
            aspect_ratio: Optional aspect ratio
            resolution: Optional resolution
            remove_watermark: Whether to attempt watermark removal (default: True)
            **kwargs: Additional parameters for image generation
        
        Returns:
            Path to the saved image file
        """
        result = self.generate_image(prompt, model=model, style=style, aspect_ratio=aspect_ratio, resolution=resolution, **kwargs)
        
        # Handle xAI API response format
        # xAI typically returns: {"data": [{"url": "...", "b64_json": "..."}]}
        image_url = None
        if isinstance(result, dict):
            # Check for xAI format: data array with url or b64_json
            if 'data' in result and isinstance(result['data'], list) and len(result['data']) > 0:
                first_item = result['data'][0]
                if 'url' in first_item:
                    image_url = first_item['url']
                elif 'b64_json' in first_item:
                    # Handle base64 encoded image
                    from PIL import Image
                    import base64
                    import io
                    
                    image_data = first_item['b64_json']
                    image_bytes = base64.b64decode(image_data)
                    image = Image.open(io.BytesIO(image_bytes))
                    
                    # Ensure white background for coloring book style
                    if style and style.lower() == 'coloring_book':
                        image = self._ensure_white_background(image)
                    
                    # Save temporarily
                    temp_path = output_path + '.temp'
                    image.save(temp_path)
                    
                    # Remove watermark if requested
                    if remove_watermark:
                        try:
                            self.remove_watermark(temp_path, output_path)
                            os.remove(temp_path)
                        except Exception as e:
                            print(f"Warning: Watermark removal failed: {str(e)}")
                            os.rename(temp_path, output_path)
                    else:
                        os.rename(temp_path, output_path)
                    
                    return output_path
            # Fallback to other possible formats
            else:
                image_url = result.get('image_url') or result.get('url') or result.get('data')
        
        if not image_url:
            raise ValueError(f"Unexpected API response format. Could not find image URL or data in: {result}")
        
        downloaded_path = self.download_image(image_url, output_path, remove_watermark=remove_watermark)
        
        # Ensure white background for coloring book style (for downloaded images)
        if style and style.lower() == 'coloring_book':
            from PIL import Image
            try:
                image = Image.open(downloaded_path)
                image = self._ensure_white_background(image)
                image.save(downloaded_path, quality=95)
            except Exception as e:
                print(f"Warning: Could not ensure white background: {str(e)}")
        
        return downloaded_path
    
    def generate_multiple(
        self,
        prompt: str,
        count: int = 10,
        output_dir: str = "generated_images",
        model: str = "grok-2-image",
        style: Optional[str] = None,
        aspect_ratio: Optional[str] = None,
        resolution: Optional[str] = None,
        remove_watermark: bool = True,
        **kwargs
    ) -> List[str]:
        """
        Generate multiple images and save them locally
        
        Args:
            prompt: Text description of the image to generate
            count: Number of images to generate (default: 10)
            output_dir: Directory where to save the generated images
            model: Model to use for image generation (default: "grok-2-image")
            style: Optional artistic style (e.g., 'oil_painting', 'watercolor', 'sketch', etc.)
            aspect_ratio: Optional aspect ratio
            resolution: Optional resolution
            remove_watermark: Whether to attempt watermark removal (default: True)
            **kwargs: Additional parameters for image generation
        
        Returns:
            List of paths to the saved image files
        """
        import os
        from pathlib import Path
        
        # Create output directory if it doesn't exist
        os.makedirs(output_dir, exist_ok=True)
        
        saved_paths = []
        
        for i in range(count):
            try:
                # Generate filename with index
                file_extension = Path(output_dir).suffix or '.png'
                if not file_extension.startswith('.'):
                    file_extension = '.png'
                
                # If output_dir is a directory, create numbered filenames
                if os.path.isdir(output_dir) or not os.path.exists(output_dir):
                    output_path = os.path.join(output_dir, f"image_{i+1:03d}.png")
                else:
                    # If output_dir is a file path, use it as template
                    base_path = Path(output_dir)
                    output_path = str(base_path.parent / f"{base_path.stem}_{i+1:03d}{base_path.suffix}")
                
                print(f"Generating image {i+1}/{count}...")
                
                image_path = self.generate_and_save(
                    prompt=prompt,
                    output_path=output_path,
                    model=model,
                    style=style,
                    aspect_ratio=aspect_ratio,
                    resolution=resolution,
                    remove_watermark=remove_watermark,
                    **kwargs
                )
                
                saved_paths.append(image_path)
                print(f"✓ Saved: {image_path}")
                
            except Exception as e:
                print(f"✗ Error generating image {i+1}: {str(e)}")
                # Continue with next image even if one fails
        
        return saved_paths

