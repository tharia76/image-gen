#!/usr/bin/env python3
"""
Simple script to download images from Grok Imagine posts or direct URLs
"""

import sys
import requests
import os
import re
from urllib.parse import urlparse

def download_image(url, output_dir='grok_images'):
    """Download a single image"""
    os.makedirs(output_dir, exist_ok=True)
    
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Referer': 'https://grok.com/'
        }
        
        response = requests.get(url, headers=headers, timeout=30, stream=True)
        response.raise_for_status()
        
        # Get filename
        parsed = urlparse(url)
        filename = os.path.basename(parsed.path)
        if not filename or '.' not in filename:
            filename = f"image_{hash(url) % 10000}.jpg"
        
        filepath = os.path.join(output_dir, filename)
        
        # Avoid overwriting
        counter = 1
        base, ext = os.path.splitext(filepath)
        while os.path.exists(filepath):
            filepath = f"{base}_{counter}{ext}"
            counter += 1
        
        with open(filepath, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
        
        size = os.path.getsize(filepath) / 1024
        print(f"✓ Downloaded: {os.path.basename(filepath)} ({size:.1f} KB)")
        return filepath
    
    except Exception as e:
        print(f"✗ Error downloading {url}: {str(e)}")
        return None

def extract_grok_image_urls(url):
    """Try to extract image URLs from Grok Imagine page"""
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()
        
        content = response.text
        
        # Look for common CDN patterns
        patterns = [
            r'https?://[^\s"\'<>\)]+cdn[^\s"\'<>\)]+\.(?:jpg|jpeg|png|webp)',
            r'https?://[^\s"\'<>\)]+storage[^\s"\'<>\)]+\.(?:jpg|jpeg|png|webp)',
            r'https?://[^\s"\'<>\)]+s3[^\s"\'<>\)]+\.(?:jpg|jpeg|png|webp)',
            r'https?://[^\s"\'<>\)]+amazonaws[^\s"\'<>\)]+\.(?:jpg|jpeg|png|webp)',
            r'https?://[^\s"\'<>\)]+\.(?:jpg|jpeg|png|webp)(?:\?[^\s"\'<>\)]*)?',
        ]
        
        urls = set()
        for pattern in patterns:
            found = re.findall(pattern, content, re.IGNORECASE)
            for url in found:
                url = url.rstrip('.,;:!?)')
                # Filter out common non-image URLs
                if any(skip in url.lower() for skip in ['favicon', 'logo', 'icon', 'avatar']):
                    continue
                if 'image' in url.lower() or 'photo' in url.lower() or 'img' in url.lower():
                    urls.add(url)
        
        return list(urls)
    
    except Exception as e:
        print(f"Error fetching page: {str(e)}")
        return []

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python3 download_grok.py <url_or_image_url>")
        print("\nExamples:")
        print("  python3 download_grok.py https://grok.com/imagine/post/...")
        print("  python3 download_grok.py https://cdn.example.com/image.jpg")
        sys.exit(1)
    
    url = sys.argv[1]
    output_dir = sys.argv[2] if len(sys.argv) > 2 else 'grok_images'
    
    # Check if it's a direct image URL
    if url.lower().endswith(('.jpg', '.jpeg', '.png', '.gif', '.webp', '.svg')):
        print(f"Downloading direct image: {url}")
        download_image(url, output_dir)
    else:
        print(f"Extracting images from: {url}")
        image_urls = extract_grok_image_urls(url)
        
        if not image_urls:
            print("No image URLs found. The page might:")
            print("  1. Require authentication")
            print("  2. Load images via JavaScript/API")
            print("  3. Use a different URL structure")
            print("\nTry:")
            print("  1. Right-click the image on the webpage and 'Copy Image Address'")
            print("  2. Use that direct URL with this script")
            print("  3. Or use browser DevTools to find the image URLs")
        else:
            print(f"Found {len(image_urls)} potential image URL(s)")
            for i, img_url in enumerate(image_urls, 1):
                print(f"\n[{i}/{len(image_urls)}] {img_url[:80]}...")
                download_image(img_url, output_dir)


