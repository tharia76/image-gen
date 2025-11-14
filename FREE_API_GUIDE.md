# Free Image Generation APIs Guide

## Available Free Providers

### 1. Hugging Face Inference API (Recommended - Easiest)
- **Free tier**: Yes, works without API key (rate limited)
- **API Key**: Optional (get at https://huggingface.co/settings/tokens)
- **Models**: Stable Diffusion XL and others
- **Setup**: 
  ```bash
  # Optional: Add to .env
  HUGGINGFACE_API_KEY=your_key_here
  ```

### 2. Replicate
- **Free tier**: Yes, with API key
- **API Key**: Required (get at https://replicate.com/account/api-tokens)
- **Models**: Various Stable Diffusion models
- **Setup**:
  ```bash
  # Add to .env
  REPLICATE_API_TOKEN=your_token_here
  ```

### 3. Stability AI
- **Free tier**: Limited free credits
- **API Key**: Required (get at https://platform.stability.ai/)
- **Models**: Stable Diffusion XL
- **Setup**:
  ```bash
  # Add to .env
  STABILITY_API_KEY=your_key_here
  ```

## Usage Examples

### Using Hugging Face (No API key needed)
```python
from free_image_client import FreeImageClient

client = FreeImageClient(provider="huggingface")
image_path = client.generate_and_save(
    prompt="A golden retriever",
    style="coloring_book",
    output_path="dog.png"
)
```

### Using Replicate
```python
client = FreeImageClient(provider="replicate", api_key="your_key")
image_path = client.generate_and_save("A golden retriever", style="coloring_book")
```

### Generate Multiple Images
```python
client = FreeImageClient(provider="huggingface")
paths = client.generate_multiple(
    prompt="Golden Retriever",
    count=10,
    style="coloring_book",
    output_dir="dogs"
)
```

## Integration with Web App

To use free APIs in the web app, update `app.py`:

```python
from free_image_client import FreeImageClient

# Replace GrokImagineClient with FreeImageClient
client = FreeImageClient(provider="huggingface")  # or "replicate", "stability"
```

## Notes

- **Hugging Face**: Best for getting started - no API key required, but may have rate limits
- **Replicate**: Good free tier, requires API key
- **Stability AI**: High quality but limited free credits
- All providers support the same style options (oil_painting, coloring_book, etc.)
- Watermark removal is not needed for free APIs (they don't add watermarks)




