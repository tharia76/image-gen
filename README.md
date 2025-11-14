# Grok Imagine Image Generation Project

A Python project that connects to Grok Imagine API to generate images based on text prompts.

## Features

- 🎨 Generate images from text prompts
- 📥 Download and save generated images
- ⚙️ Customizable aspect ratios and resolutions
- 🔒 Secure API key management using environment variables
- 📝 Easy-to-use command-line interface
- 🐍 Simple Python API for integration

## Prerequisites

- Python 3.7 or higher
- A Grok Imagine API key (sign up at [xAI](https://x.ai/) or Grok Imagine platform)

## Installation

1. **Clone or navigate to the project directory:**
   ```bash
   cd /Users/saraalaskarova/Desktop/etsy
   ```

2. **Create a virtual environment (recommended):**
   ```bash
   python3 -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Set up your API key:**
   ```bash
   cp .env.example .env
   ```
   
   Then edit `.env` and add your xAI API key:
   ```
   XAI_API_KEY=your_actual_api_key_here
   ```
   
   Get your API key from: https://console.x.ai/

## Usage

### Command Line Interface

Generate an image with a simple prompt:
```bash
python main.py "A serene landscape with mountains and a river at sunset"
```

Generate with custom model:
```bash
python main.py "A futuristic cityscape" -m grok-2-image -o city.png
```

### Python API

```python
from grok_imagine_client import GrokImagineClient

# Initialize client (uses XAI_API_KEY from .env)
client = GrokImagineClient()

# Generate and save an image
image_path = client.generate_and_save(
    prompt="A cute cat playing with a ball of yarn",
    output_path="cat.png",
    model="grok-2-image",
    aspect_ratio="1:1"
)

print(f"Image saved to: {image_path}")
```

### Run Examples

```bash
python example.py
```

## API Reference

### GrokImagineClient

#### `__init__(api_key=None, base_url=None)`
Initialize the client. If `api_key` is not provided, it will be loaded from `XAI_API_KEY` environment variable (falls back to `GROK_API_KEY` for backward compatibility). Default base URL is `https://api.x.ai`.

#### `generate_image(prompt, model="grok-2-image", aspect_ratio=None, resolution=None, **kwargs)`
Generate an image based on a text prompt using xAI's image generation API. Returns a dictionary with the API response.

**Parameters:**
- `prompt` (str): Text description of the image to generate
- `model` (str): Model to use for image generation (default: "grok-2-image")
- `aspect_ratio` (str, optional): Aspect ratio (e.g., '16:9', '1:1', '9:16')
- `resolution` (str, optional): Resolution (e.g., '1080p', '4k')
- `**kwargs`: Additional parameters to pass to the API

**Returns:** Dictionary containing the API response (typically `{"data": [{"url": "...", "b64_json": "..."}]}`)

#### `download_image(image_url, save_path)`
Download an image from a URL and save it locally.

**Parameters:**
- `image_url` (str): URL of the image to download
- `save_path` (str): Local path where to save the image

**Returns:** Path to the saved image file

#### `generate_and_save(prompt, output_path="generated_image.png", model="grok-2-image", aspect_ratio=None, resolution=None, **kwargs)`
Generate an image and save it locally in one step.

**Parameters:**
- `prompt` (str): Text description of the image to generate
- `output_path` (str): Path where to save the generated image
- `model` (str): Model to use for image generation (default: "grok-2-image")
- `aspect_ratio` (str, optional): Aspect ratio
- `resolution` (str, optional): Resolution
- `**kwargs`: Additional parameters for image generation

**Returns:** Path to the saved image file

## Configuration

The API uses xAI's image generation endpoint:
- **Base URL**: `https://api.x.ai` (default, can be overridden)
- **Endpoint**: `POST /v1/images/generations`
- **Model**: `grok-2-image` (default)

Set your API key in the `.env` file:
```
XAI_API_KEY=your_api_key_here
```

Optional: Override the base URL if needed:
```
XAI_API_URL=https://api.x.ai
```

## Error Handling

The client includes comprehensive error handling for:
- Missing API keys
- Network errors
- Invalid API responses
- File system errors

## Troubleshooting

1. **"API key is required" error:**
   - Make sure you've created a `.env` file with your `XAI_API_KEY`
   - Get your API key from: https://console.x.ai/
   - Or pass the API key directly: `client = GrokImagineClient(api_key="your_key")`

2. **API endpoint errors:**
   - The default endpoint is `https://api.x.ai/v1/images/generations` which should work automatically
   - If you see connection errors, check your internet connection
   - Verify your API key is valid and has access to image generation
   - You can override the base URL if needed: `client = GrokImagineClient(base_url="https://api.x.ai")`

3. **"command not found: pip" error (macOS):**
   - On macOS, use `pip3` instead of `pip`, or better yet, create a virtual environment:
     ```bash
     python3 -m venv venv
     source venv/bin/activate
     pip install -r requirements.txt
     ```
   - After activating the virtual environment, `pip` will work correctly

4. **Import errors:**
   - Make sure you've installed all dependencies: `pip install -r requirements.txt`
   - Activate your virtual environment if you're using one
   - Make sure you're using the Python from your virtual environment: `which python` should point to `venv/bin/python`

## License

This project is provided as-is for educational and development purposes.

## Contributing

Feel free to submit issues or pull requests if you find bugs or want to add features!

