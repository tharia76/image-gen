"""
Flask web application for Grok Imagine image generation
"""

from flask import Flask, render_template, request, jsonify, send_from_directory
import os
from grok_imagine_client import GrokImagineClient
from pathlib import Path

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'static/generated'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max

# Create upload directory if it doesn't exist
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Initialize the client
try:
    client = GrokImagineClient()
except ValueError as e:
    print(f"Warning: {e}")
    client = None


@app.route('/')
def index():
    """Render the main HTML page"""
    return render_template('index.html')


@app.route('/api/generate', methods=['POST'])
def generate_images():
    """API endpoint to generate images"""
    if not client:
        return jsonify({
            'error': 'API client not initialized. Please set XAI_API_KEY in .env file.',
            'success': False
        }), 500
    
    try:
        data = request.json
        if not data:
            return jsonify({'error': 'No data provided', 'success': False}), 400
            
        animal_name = data.get('animal', '').strip()
        count = int(data.get('count', 1))
        style = data.get('style', None)
        
        if not animal_name:
            return jsonify({'error': 'Animal name is required', 'success': False}), 400
        
        if count < 1 or count > 30:
            return jsonify({'error': 'Count must be between 1 and 30', 'success': False}), 400
        
        prompt = animal_name
        
        # Create folder name from prompt: lowercase with underscores
        import re
        folder_name = prompt.lower()
        folder_name = re.sub(r'[^a-z0-9\s_-]', '', folder_name)  # Remove special chars
        folder_name = re.sub(r'[\s_-]+', '_', folder_name)  # Replace spaces, dashes, underscores with single underscore
        folder_name = folder_name.strip('_')  # Remove leading/trailing underscores
        
        # Ensure folder name is not empty
        if not folder_name:
            folder_name = 'generated_images'
        
        # Create output directory based on prompt name
        output_dir = os.path.join(app.config['UPLOAD_FOLDER'], folder_name)
        os.makedirs(output_dir, exist_ok=True)
        
        print(f"Saving images to folder: {output_dir}")
        
        # Generate images with high resolution (300 DPI equivalent)
        print(f"Generating {count} images with prompt: '{prompt}', style: {style}")
        
        try:
            saved_paths = client.generate_multiple(
                prompt=prompt,
                count=count,
                output_dir=output_dir,
                model="grok-2-image",
                style=style if style else None,
                resolution="4k"  # Request high resolution for 300 DPI quality
            )
        except Exception as gen_error:
            import traceback
            error_trace = traceback.format_exc()
            print(f"Error during image generation: {error_trace}")
            return jsonify({
                'error': f'Failed to generate images: {str(gen_error)}',
                'success': False,
                'details': error_trace if app.debug else None
            }), 500
        
        print(f"Generated {len(saved_paths)} images")
        
        if not saved_paths:
            return jsonify({
                'error': 'No images were generated. Please check the console for error messages.',
                'success': False
            }), 500
        
        # Convert absolute paths to relative URLs
        image_urls = []
        for path in saved_paths:
            if not path:
                continue
            
            try:
                # Path is absolute, convert to relative URL
                if os.path.isabs(path):
                    # Get path relative to current directory
                    rel_path = os.path.relpath(path)
                else:
                    rel_path = path
                
                # Ensure it starts with static/
                if not rel_path.startswith('static/'):
                    rel_path = 'static/' + rel_path.lstrip('/')
                
                # Convert to URL format
                url_path = f"/{rel_path.replace(os.sep, '/')}"
                image_urls.append(url_path)
                print(f"Added image URL: {url_path}")
            except Exception as path_error:
                print(f"Error converting path {path}: {str(path_error)}")
                continue
        
        if not image_urls:
            return jsonify({
                'error': 'Images were generated but could not be converted to URLs. Check file paths.',
                'success': False
            }), 500
        
        return jsonify({
            'success': True,
            'images': image_urls,
            'count': len(image_urls),
            'folder_name': folder_name,
            'model': 'grok-2-image',
            'provider': 'xAI/Grok'
        })
        
    except ValueError as e:
        return jsonify({
            'error': f'Invalid input: {str(e)}',
            'success': False
        }), 400
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        print(f"Error in generate_images: {error_trace}")
        return jsonify({
            'error': str(e),
            'success': False,
            'traceback': error_trace if app.debug else None
        }), 500


@app.route('/static/<path:filename>')
def serve_static(filename):
    """Serve static files"""
    return send_from_directory('static', filename)


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5001))  # Use port 5001 by default (5000 is often used by AirPlay on macOS)
    print("Starting Flask server...")
    print(f"Open your browser and go to: http://localhost:{port}")
    app.run(debug=True, host='0.0.0.0', port=port)

