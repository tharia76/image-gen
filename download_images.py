#!/usr/bin/env python3
"""
Download all images from a website

Usage:
    python download_images.py <url> [--output-dir <directory>] [--types jpg,png,svg] [--use-selenium]
"""

import argparse
import os
import re
import sys
import time
from urllib.parse import urljoin, urlparse
import requests
from bs4 import BeautifulSoup

# Try to import selenium (optional)
try:
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    SELENIUM_AVAILABLE = True
except ImportError:
    SELENIUM_AVAILABLE = False


def is_valid_image_url(url, allowed_types=None):
    """Check if URL points to an image"""
    if allowed_types is None:
        allowed_types = ['jpg', 'jpeg', 'png', 'gif', 'svg', 'webp', 'bmp', 'ico']
    
    parsed = urlparse(url)
    path = parsed.path.lower()
    
    # Check file extension
    for ext in allowed_types:
        if path.endswith(f'.{ext}'):
            return True
    
    # Check if URL contains image indicators
    if '/image/' in path or '/img/' in path or '/photo/' in path:
        return True
    
    return False


def get_image_urls_selenium(url, allowed_types=None):
    """Extract image URLs using Selenium (for JS-rendered pages)"""
    if not SELENIUM_AVAILABLE:
        print("Selenium not available. Install with: pip install selenium")
        return []
    
    driver = None
    try:
        chrome_options = Options()
        chrome_options.add_argument('--headless')
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--disable-gpu')
        chrome_options.add_argument('user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36')
        
        # Try to set Chrome binary location for macOS
        import platform
        if platform.system() == 'Darwin':
            chrome_binary = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
            if os.path.exists(chrome_binary):
                chrome_options.binary_location = chrome_binary
        
        driver = webdriver.Chrome(options=chrome_options)
        driver.get(url)
        
        # Wait for page to load
        time.sleep(3)
        
        # Scroll to load lazy-loaded images
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(2)
        
        image_urls = set()
        
        # Find all img elements
        img_elements = driver.find_elements(By.TAG_NAME, 'img')
        for img in img_elements:
            src = img.get_attribute('src') or img.get_attribute('data-src') or img.get_attribute('data-lazy-src') or img.get_attribute('data-original')
            if src and not src.startswith('data:'):
                absolute_url = urljoin(url, src)
                if is_valid_image_url(absolute_url, allowed_types):
                    image_urls.add(absolute_url)
        
        # Get page source and search for image URLs
        page_source = driver.page_source
        image_pattern = r'https?://[^\s"\'<>\)]+\.(?:jpg|jpeg|png|gif|webp|svg|bmp)(?:\?[^\s"\'<>\)]*)?'
        found_urls = re.findall(image_pattern, page_source, re.IGNORECASE)
        for found_url in found_urls:
            found_url = found_url.rstrip('.,;:!?)')
            if is_valid_image_url(found_url, allowed_types):
                image_urls.add(found_url)
        
        return list(image_urls)
    
    except Exception as e:
        print(f"Error with Selenium: {str(e)}")
        return []
    finally:
        if driver:
            driver.quit()


def get_image_urls(url, allowed_types=None, use_selenium=False):
    """Extract all image URLs from a webpage"""
    if use_selenium and SELENIUM_AVAILABLE:
        print("Using Selenium to render JavaScript content...")
        return get_image_urls_selenium(url, allowed_types)
    
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.content, 'html.parser')
        image_urls = set()
        
        # Find all img tags
        for img in soup.find_all('img'):
            src = img.get('src') or img.get('data-src') or img.get('data-lazy-src') or img.get('data-original')
            if src:
                # Convert relative URLs to absolute
                absolute_url = urljoin(url, src)
                if is_valid_image_url(absolute_url, allowed_types):
                    image_urls.add(absolute_url)
        
        # Find all links that might be images
        for link in soup.find_all('a', href=True):
            href = link['href']
            absolute_url = urljoin(url, href)
            if is_valid_image_url(absolute_url, allowed_types):
                image_urls.add(absolute_url)
        
        # Find images in CSS background-image
        for style in soup.find_all(style=True):
            style_content = style.get('style', '')
            urls = re.findall(r'url\(["\']?([^"\']+)["\']?\)', style_content)
            for url in urls:
                absolute_url = urljoin(url, url)
                if is_valid_image_url(absolute_url, allowed_types):
                    image_urls.add(absolute_url)
        
        # Search for image URLs in the raw HTML (for JS-rendered content)
        html_content = response.text
        # Find URLs that look like images
        image_pattern = r'https?://[^\s"\'<>\)]+\.(?:jpg|jpeg|png|gif|webp|svg|bmp)(?:\?[^\s"\'<>\)]*)?'
        found_urls = re.findall(image_pattern, html_content, re.IGNORECASE)
        for found_url in found_urls:
            # Clean up URL (remove trailing punctuation)
            found_url = found_url.rstrip('.,;:!?)')
            if is_valid_image_url(found_url, allowed_types):
                image_urls.add(found_url)
        
        # Search in script tags for JSON data that might contain image URLs
        for script in soup.find_all('script'):
            script_content = script.string or ''
            # Look for JSON-like structures with image URLs
            json_urls = re.findall(r'["\'](https?://[^"\']+\.(?:jpg|jpeg|png|gif|webp|svg))["\']', script_content, re.IGNORECASE)
            for json_url in json_urls:
                if is_valid_image_url(json_url, allowed_types):
                    image_urls.add(json_url)
        
        return list(image_urls)
    
    except Exception as e:
        print(f"Error fetching webpage: {str(e)}")
        return []


def download_image(url, output_dir, filename=None):
    """Download a single image"""
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        response = requests.get(url, headers=headers, timeout=30, stream=True)
        response.raise_for_status()
        
        # Get filename from URL if not provided
        if not filename:
            parsed = urlparse(url)
            filename = os.path.basename(parsed.path)
            if not filename or '.' not in filename:
                # Generate filename from URL
                filename = f"image_{hash(url) % 10000}.jpg"
        
        # Clean filename
        filename = re.sub(r'[^\w\-_\.]', '_', filename)
        
        filepath = os.path.join(output_dir, filename)
        
        # Avoid overwriting - add number if exists
        counter = 1
        base, ext = os.path.splitext(filepath)
        while os.path.exists(filepath):
            filepath = f"{base}_{counter}{ext}"
            counter += 1
        
        # Download and save
        with open(filepath, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
        
        return filepath
    
    except Exception as e:
        print(f"Error downloading {url}: {str(e)}")
        return None


def main():
    parser = argparse.ArgumentParser(description='Download all images from a website')
    parser.add_argument('url', help='Website URL to download images from')
    parser.add_argument('--output-dir', '-o', default='downloaded_images',
                       help='Output directory (default: downloaded_images)')
    parser.add_argument('--types', default='jpg,jpeg,png,gif,svg,webp',
                       help='Comma-separated list of image types to download')
    parser.add_argument('--max-size', type=int, default=None,
                       help='Maximum file size in MB (optional)')
    parser.add_argument('--use-selenium', action='store_true',
                       help='Use Selenium to render JavaScript (requires Chrome/Chromium)')
    
    args = parser.parse_args()
    
    # Create output directory
    os.makedirs(args.output_dir, exist_ok=True)
    
    # Parse allowed types
    allowed_types = [t.strip().lower().lstrip('.') for t in args.types.split(',')]
    
    print(f"Fetching images from: {args.url}")
    print(f"Output directory: {args.output_dir}")
    print(f"Allowed types: {', '.join(allowed_types)}")
    if args.use_selenium:
        print("Mode: Selenium (JavaScript rendering)")
    print("-" * 50)
    
    # Get all image URLs
    image_urls = get_image_urls(args.url, allowed_types, use_selenium=args.use_selenium)
    
    if not image_urls:
        print("No images found on the webpage.")
        return
    
    print(f"Found {len(image_urls)} image(s)")
    print("-" * 50)
    
    # Download images
    downloaded = 0
    failed = 0
    
    for i, url in enumerate(image_urls, 1):
        print(f"[{i}/{len(image_urls)}] Downloading: {url[:80]}...")
        
        # Check file size if specified
        if args.max_size:
            try:
                head_response = requests.head(url, timeout=10)
                content_length = head_response.headers.get('Content-Length')
                if content_length:
                    size_mb = int(content_length) / (1024 * 1024)
                    if size_mb > args.max_size:
                        print(f"  Skipped: File too large ({size_mb:.2f} MB)")
                        continue
            except:
                pass  # Continue if HEAD request fails
        
        filepath = download_image(url, args.output_dir)
        if filepath:
            size = os.path.getsize(filepath) / 1024  # KB
            print(f"  ✓ Saved: {os.path.basename(filepath)} ({size:.1f} KB)")
            downloaded += 1
        else:
            failed += 1
    
    print("-" * 50)
    print(f"Download complete!")
    print(f"  Successfully downloaded: {downloaded}")
    print(f"  Failed: {failed}")
    print(f"  Images saved to: {os.path.abspath(args.output_dir)}")


if __name__ == '__main__':
    main()

