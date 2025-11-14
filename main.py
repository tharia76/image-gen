"""
Main script to generate images using Grok Imagine
"""

import argparse
import os
from grok_imagine_client import GrokImagineClient


def main():
    parser = argparse.ArgumentParser(description='Generate images using Grok Imagine')
    parser.add_argument('prompt', help='Text prompt describing the image to generate')
    parser.add_argument('-o', '--output', default='generated_image.png',
                       help='Output file path (default: generated_image.png)')
    parser.add_argument('-a', '--aspect-ratio', help='Aspect ratio (e.g., 16:9, 1:1, 9:16)')
    parser.add_argument('-r', '--resolution', help='Resolution (e.g., 1080p, 4k)')
    parser.add_argument('--api-key', help='xAI API key (overrides XAI_API_KEY env var)')
    parser.add_argument('--api-url', help='xAI API base URL (overrides XAI_API_URL env var, default: https://api.x.ai)')
    parser.add_argument('-m', '--model', default='grok-2-image', help='Model to use (default: grok-2-image)')
    parser.add_argument('-n', '--count', type=int, default=1, help='Number of images to generate (default: 1)')
    parser.add_argument('-s', '--style', help='Artistic style (e.g., oil_painting, watercolor, sketch, etc.)')
    
    args = parser.parse_args()
    
    try:
        # Initialize client
        client = GrokImagineClient(api_key=args.api_key, base_url=args.api_url)
        
        if args.count > 1:
            # Generate multiple images
            print(f"Generating {args.count} images with prompt: '{args.prompt}'...")
            if args.style:
                print(f"Style: {args.style}")
            
            # Use output as directory name, default to "generated_images"
            import os
            if args.output.endswith(('.png', '.jpg', '.jpeg', '.gif', '.webp')):
                # If output is a file, use its directory or default to "generated_images"
                output_dir = os.path.dirname(args.output) or "generated_images"
            else:
                # Use output as directory name
                output_dir = args.output if args.output != "generated_image.png" else "generated_images"
            
            saved_paths = client.generate_multiple(
                prompt=args.prompt,
                count=args.count,
                output_dir=output_dir,
                model=args.model,
                style=args.style,
                aspect_ratio=args.aspect_ratio,
                resolution=args.resolution
            )
            
            print(f"\n✓ Successfully generated {len(saved_paths)}/{args.count} images")
            print(f"Images saved in: {output_dir}")
        else:
            # Generate single image
            print(f"Generating image with prompt: '{args.prompt}'...")
            if args.style:
                print(f"Style: {args.style}")
            
            output_path = client.generate_and_save(
                prompt=args.prompt,
                output_path=args.output,
                model=args.model,
                style=args.style,
                aspect_ratio=args.aspect_ratio,
                resolution=args.resolution
            )
            
            print(f"✓ Image successfully generated and saved to: {output_path}")
        
    except Exception as e:
        print(f"✗ Error: {str(e)}")
        return 1
    
    return 0


if __name__ == '__main__':
    exit(main())

