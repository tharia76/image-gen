"""
Flask web application using FREE image generation APIs
Supports Hugging Face, Replicate, and Stability AI
"""

from flask import Flask, render_template, request, jsonify, send_from_directory
import os
import base64
from PIL import Image
import numpy as np
from free_image_client import FreeImageClient
from grok_imagine_client import GrokImagineClient

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'static/generated'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max

# Create upload directory if it doesn't exist
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)


@app.route('/')
def index():
    """Render the main HTML page"""
    return render_template('index.html')


@app.route('/api/generate', methods=['POST'])
def generate_images():
    """API endpoint to generate images"""
    try:
        data = request.json
        animal_name = data.get('animal', '').strip()
        count = int(data.get('count', 1))
        style = data.get('style', None)
        
        if not animal_name:
            return jsonify({'error': 'Animal name is required'}), 400
        
        if count < 1 or count > 30:
            return jsonify({'error': 'Count must be between 1 and 30'}), 400
        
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
        print(f"Generating {count} images with prompt: '{prompt}', style: {style}")
        
        # Get provider choice from request (default to stability)
        requested_provider = data.get('provider', 'stability').lower()
        
        # Initialize the appropriate client based on user choice
        generation_client = None
        model_name = None
        provider_name = None
        
        if requested_provider == 'grok':
            try:
                generation_client = GrokImagineClient()
                model_name = 'grok-2-image'
                provider_name = 'xAI/Grok'
                print(f"✓ Using Grok/xAI for image generation")
            except Exception as e:
                return jsonify({
                    'error': f'Grok client initialization failed: {str(e)}. Please check XAI_API_KEY in .env file.',
                    'success': False
                }), 500
        else:
            # Use Stability AI or other free providers
            try:
                generation_client = FreeImageClient(provider='stability')
                model_name = getattr(generation_client, 'model', 'sd3')
                provider_name = 'Stability AI'
                print(f"✓ Using Stability AI for image generation")
            except Exception as e:
                return jsonify({
                    'error': f'Stability AI client initialization failed: {str(e)}. Please check STABILITY_API_KEY in .env file.',
                    'success': False
                }), 500
        
        # Generate images using the selected client
        try:
            if requested_provider == 'grok':
                saved_paths = generation_client.generate_multiple(
                    prompt=prompt,
                    count=count,
                    output_dir=output_dir,
                    model="grok-2-image",
                    style=style if style else None,
                    resolution="4k"
                )
            else:
                saved_paths = generation_client.generate_multiple(
                    prompt=prompt,
                    count=count,
                    output_dir=output_dir,
                    style=style if style else None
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
                if os.path.isabs(path):
                    rel_path = os.path.relpath(path)
                else:
                    rel_path = path
                
                if not rel_path.startswith('static/'):
                    rel_path = 'static/' + rel_path.lstrip('/')
                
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
            'model': model_name,
            'provider': provider_name
        })
        
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        print(f"Error in generate_images: {error_trace}")
        return jsonify({
            'error': str(e),
            'traceback': error_trace if app.debug else None
        }), 500


@app.route('/api/convert-to-svg', methods=['POST'])
def convert_to_svg():
    """API endpoint to convert PNG images to SVG format"""
    try:
        data = request.json
        folder_name = data.get('folder_name', '').strip()
        image_path = data.get('image_path', '').strip()
        method = data.get('method', 'vectorize').lower()  # 'embed' or 'vectorize'
        
        if not folder_name and not image_path:
            return jsonify({'error': 'Either folder_name or image_path is required'}), 400
        
        svg_paths = []
        
        if image_path:
            # Convert single image
            if not os.path.exists(image_path):
                # Try relative path
                image_path = os.path.join(app.config['UPLOAD_FOLDER'], image_path.lstrip('/'))
                if not os.path.exists(image_path):
                    return jsonify({'error': f'Image not found: {image_path}'}), 404
            
            svg_path = convert_png_to_svg(image_path, method=method)
            rel_path = os.path.relpath(svg_path)
            if not rel_path.startswith('static/'):
                rel_path = 'static/' + rel_path.lstrip('/')
            svg_paths.append(f"/{rel_path.replace(os.sep, '/')}")
        else:
            # Convert all images in folder
            folder_path = os.path.join(app.config['UPLOAD_FOLDER'], folder_name)
            if not os.path.exists(folder_path):
                return jsonify({'error': f'Folder {folder_name} not found'}), 404
            
            # Get all PNG files
            for filename in sorted(os.listdir(folder_path)):
                if filename.lower().endswith('.png') and not filename.endswith('_collage.png'):
                    img_path = os.path.join(folder_path, filename)
                    try:
                        svg_path = convert_png_to_svg(img_path, method=method)
                        rel_path = os.path.relpath(svg_path)
                        if not rel_path.startswith('static/'):
                            rel_path = 'static/' + rel_path.lstrip('/')
                        svg_paths.append(f"/{rel_path.replace(os.sep, '/')}")
                    except Exception as e:
                        print(f"Error converting {filename} to SVG: {str(e)}")
                        continue
        
        if not svg_paths:
            return jsonify({'error': 'No images were converted'}), 404
        
        return jsonify({
            'success': True,
            'svg_paths': svg_paths,
            'count': len(svg_paths),
            'method': method
        })
        
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        print(f"Error converting to SVG: {error_trace}")
        return jsonify({
            'error': str(e),
            'traceback': error_trace if app.debug else None
        }), 500


def convert_png_to_svg(png_path, method='vectorize', threshold=128):
    """
    Convert PNG to SVG format
    
    Args:
        png_path: Path to PNG image
        method: 'embed' (embed PNG as base64) or 'vectorize' (true vectorization)
        threshold: Threshold for black/white conversion (for vectorize method)
    
    Returns:
        Path to the created SVG file
    """
    if method == 'embed':
        return _embed_png_in_svg(png_path)
    else:
        return _vectorize_png_to_svg(png_path, threshold)


def _embed_png_in_svg(png_path):
    """Embed PNG as base64 in SVG wrapper (quick method)"""
    # Read PNG file and encode as base64
    with open(png_path, 'rb') as f:
        png_data = base64.b64encode(f.read()).decode('utf-8')
    
    # Get image dimensions
    img = Image.open(png_path)
    width, height = img.size
    
    # Create SVG with embedded PNG
    svg_content = f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" 
     width="{width}" height="{height}" viewBox="0 0 {width} {height}">
    <image width="{width}" height="{height}" 
           xlink:href="data:image/png;base64,{png_data}"/>
</svg>'''
    
    # Save SVG
    svg_path = png_path.rsplit('.', 1)[0] + '.svg'
    with open(svg_path, 'w', encoding='utf-8') as f:
        f.write(svg_content)
    
    return svg_path


def _vectorize_png_to_svg(png_path, threshold=128):
    """
    Convert PNG to SVG by tracing the image exactly as-is
    Creates vector paths that faithfully represent the original raster image
    """
    # Load image
    img = Image.open(png_path)
    width, height = img.size
    
    # Convert to grayscale if needed
    if img.mode != 'L':
        img = img.convert('L')
    
    # Convert to numpy array
    img_array = np.array(img)
    
    # Threshold to create binary image (black and white)
    binary = (img_array < threshold).astype(np.uint8) * 255
    
    svg_content_parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="white"/>',
    ]
    
    # Trace all black pixels exactly as they appear
    visited = np.zeros_like(binary, dtype=bool)
    
    def get_neighbors(x, y):
        """Get neighboring black pixels"""
        neighbors = []
        # Check 8-connected neighbors
        for dx in [-1, 0, 1]:
            for dy in [-1, 0, 1]:
                if dx == 0 and dy == 0:
                    continue
                nx, ny = x + dx, y + dy
                if 0 <= nx < width and 0 <= ny < height:
                    if binary[ny, nx] == 255 and not visited[ny, nx]:
                        neighbors.append((nx, ny))
        return neighbors
    
    # Trace paths from all black pixels
    paths = []
    path_count = 0
    max_paths = 2000  # Allow many paths
    
    # Trace all connected black pixels
    for y in range(height):
        for x in range(width):
            if binary[y, x] == 255 and not visited[y, x] and path_count < max_paths:
                path_points = []
                stack = [(x, y)]
                
                while stack and len(path_points) < 5000:  # Allow long paths
                    cx, cy = stack.pop()
                    if visited[cy, cx]:
                        continue
                    
                    visited[cy, cx] = True
                    path_points.append((cx, cy))
                    
                    # Add all neighbors
                    next_neighbors = get_neighbors(cx, cy)
                    if next_neighbors:
                        # Prioritize straight continuation for cleaner paths
                        if len(path_points) > 1:
                            last_point = path_points[-2]
                            next_neighbors.sort(key=lambda p: 
                                abs(p[0] - last_point[0]) + abs(p[1] - last_point[1]))
                        stack.extend(next_neighbors)
                
                if len(path_points) > 1:  # At least 2 points
                    paths.append(path_points)
                    path_count += 1
    
    # Create SVG paths - minimal simplification to preserve exact shape
    for path in paths:
        if len(path) < 2:
            continue
        
        # Light simplification - only remove points that are very close together
        simplified = _simplify_path_light(path)
        
        if len(simplified) < 2:
            continue
        
        # Create path string
        path_str = f"M {simplified[0][0]} {simplified[0][1]}"
        for point in simplified[1:]:
            path_str += f" L {point[0]} {point[1]}"
        
        svg_content_parts.append(
            f'<path d="{path_str}" fill="none" stroke="black" stroke-width="2.0" stroke-linecap="round" stroke-linejoin="round"/>'
        )
    
    # If no paths found, fall back to embedding
    if len(paths) == 0:
        print(f"Falling back to embed method for {png_path} (no paths found)")
        return _embed_png_in_svg(png_path)
    
    svg_content_parts.append('</svg>')
    svg_content = '\n'.join(svg_content_parts)
    
    # Save SVG
    svg_path = png_path.rsplit('.', 1)[0] + '.svg'
    with open(svg_path, 'w', encoding='utf-8') as f:
        f.write(svg_content)
    
    print(f"Created vectorized SVG: {svg_path} ({len(paths)} paths)")
    return svg_path


def _simplify_path_light(path, min_distance=1.5):
    """
    Light simplification - only removes points that are very close together
    Preserves the exact shape of the image
    """
    if len(path) < 3:
        return path
    
    simplified = [path[0]]
    
    for i in range(1, len(path) - 1):
        prev_point = simplified[-1]
        curr_point = path[i]
        
        # Calculate distance
        dist = ((curr_point[0] - prev_point[0])**2 + 
                (curr_point[1] - prev_point[1])**2)**0.5
        
        # Only skip if points are very close together
        if dist > min_distance:
            simplified.append(curr_point)
    
    simplified.append(path[-1])
    
    return simplified


def _skeletonize(binary):
    """
    Improved skeletonization that captures all lines
    Uses distance transform to find centerlines
    """
    height, width = binary.shape
    skeleton = np.zeros_like(binary, dtype=bool)
    
    # More inclusive approach: include all black pixels initially
    # Then thin them intelligently
    skeleton = (binary == 255).copy()
    
    # Use iterative thinning to find centerlines
    # Keep thinning until no more pixels can be removed
    changed = True
    iterations = 0
    max_iterations = 50
    
    while changed and iterations < max_iterations:
        changed = False
        iterations += 1
        to_remove = []
        
        for y in range(1, height - 1):
            for x in range(1, width - 1):
                if not skeleton[y, x]:
                    continue
                
                # Count neighbors
                neighbors = [
                    skeleton[y-1, x-1], skeleton[y-1, x], skeleton[y-1, x+1],
                    skeleton[y, x-1], skeleton[y, x+1],
                    skeleton[y+1, x-1], skeleton[y+1, x], skeleton[y+1, x+1]
                ]
                n_count = sum(neighbors)
                
                # Count black neighbors in original image
                orig_neighbors = [
                    binary[y-1, x-1], binary[y-1, x], binary[y-1, x+1],
                    binary[y, x-1], binary[y, x+1],
                    binary[y+1, x-1], binary[y+1, x], binary[y+1, x+1]
                ]
                orig_count = sum(1 for n in orig_neighbors if n == 255)
                
                # Keep if:
                # - It's an endpoint (1 neighbor)
                # - It's part of a thin line (2 neighbors)
                # - It's a junction (3+ neighbors) - keep these
                # - It's isolated (0 neighbors) - keep these
                
                # Only remove if it has exactly 2 neighbors AND they're in a line
                if n_count == 2:
                    # Check if neighbors are aligned (redundant pixel)
                    neighbor_positions = []
                    for dy in [-1, 0, 1]:
                        for dx in [-1, 0, 1]:
                            if dx == 0 and dy == 0:
                                continue
                            if skeleton[y+dy, x+dx]:
                                neighbor_positions.append((dx, dy))
                    
                    if len(neighbor_positions) == 2:
                        dx1, dy1 = neighbor_positions[0]
                        dx2, dy2 = neighbor_positions[1]
                        # Check if aligned (opposite directions)
                        if (dx1 == -dx2 and dy1 == -dy2) or \
                           (abs(dx1) == abs(dx2) and abs(dy1) == abs(dy2) and 
                            dx1 * dx2 >= 0 and dy1 * dy2 >= 0):
                            # This pixel is redundant, mark for removal
                            to_remove.append((x, y))
                            changed = True
                
                # Also keep pixels that are essential for connectivity
                # Don't remove if it would disconnect regions
                if n_count == 1:  # Endpoint - always keep
                    continue
                if n_count >= 3:  # Junction - always keep
                    continue
                if orig_count >= 6:  # Thick area - keep to preserve shape
                    continue
        
        # Remove marked pixels
        for x, y in to_remove:
            skeleton[y, x] = False
    
    # Final pass: ensure we didn't remove too much
    # Add back pixels that are needed for connectivity
    for y in range(1, height - 1):
        for x in range(1, width - 1):
            if binary[y, x] == 255 and not skeleton[y, x]:
                # Check if adding this pixel would connect isolated regions
                neighbors = [
                    skeleton[y-1, x-1], skeleton[y-1, x], skeleton[y-1, x+1],
                    skeleton[y, x-1], skeleton[y, x+1],
                    skeleton[y+1, x-1], skeleton[y+1, x], skeleton[y+1, x+1]
                ]
                n_count = sum(neighbors)
                # If it has 2+ neighbors, it might be needed
                if n_count >= 2:
                    skeleton[y, x] = True
    
    return skeleton


def _simplify_path(path, tolerance=2.0):
    """
    Simplify a path by removing redundant points
    Uses a simple distance-based approach
    """
    if len(path) < 3:
        return path
    
    simplified = [path[0]]
    
    for i in range(1, len(path) - 1):
        prev_point = simplified[-1]
        curr_point = path[i]
        next_point = path[i + 1]
        
        # Calculate distances
        dist_to_prev = ((curr_point[0] - prev_point[0])**2 + 
                        (curr_point[1] - prev_point[1])**2)**0.5
        dist_to_next = ((next_point[0] - curr_point[0])**2 + 
                        (next_point[1] - curr_point[1])**2)**0.5
        
        # Calculate angle change
        dx1 = curr_point[0] - prev_point[0]
        dy1 = curr_point[1] - prev_point[1]
        dx2 = next_point[0] - curr_point[0]
        dy2 = next_point[1] - curr_point[1]
        
        # Cross product to detect angle change
        cross = abs(dx1 * dy2 - dy1 * dx2)
        
        # Keep point if:
        # - Distance is significant
        # - Angle change is significant
        # - It's not too close to previous point
        if dist_to_prev > tolerance or cross > tolerance * 0.5:
            simplified.append(curr_point)
    
    simplified.append(path[-1])
    
    # Remove points that are too close together
    final = [simplified[0]]
    for point in simplified[1:]:
        last = final[-1]
        dist = ((point[0] - last[0])**2 + (point[1] - last[1])**2)**0.5
        if dist > tolerance * 0.5:
            final.append(point)
    
    return final if len(final) >= 2 else simplified


def _remove_duplicate_paths(paths, distance_threshold=5.0):
    """
    Remove duplicate and overlapping paths
    Made less aggressive to preserve all lines
    """
    if not paths:
        return paths
    
    unique_paths = []
    
    for i, path1 in enumerate(paths):
        is_duplicate = False
        
        # Check against all previously added paths
        for j, path2 in enumerate(unique_paths):
            if _paths_overlap(path1, path2, distance_threshold):
                is_duplicate = True
                # Only replace if path1 is significantly longer
                if len(path1) > len(path2) * 1.5:
                    unique_paths[j] = path1
                break
        
        if not is_duplicate:
            unique_paths.append(path1)
    
    return unique_paths


def _paths_overlap(path1, path2, threshold):
    """
    Check if two paths overlap significantly
    Made more strict to avoid removing valid paths
    """
    if len(path1) < 2 or len(path2) < 2:
        return False
    
    # Check if start/end points are very close (likely same path)
    start1, end1 = path1[0], path1[-1]
    start2, end2 = path2[0], path2[-1]
    
    dist_start = ((start1[0] - start2[0])**2 + (start1[1] - start2[1])**2)**0.5
    dist_end = ((end1[0] - end2[0])**2 + (end1[1] - end2[1])**2)**0.5
    
    # Only consider duplicate if BOTH start and end are very close
    if dist_start < threshold * 0.5 and dist_end < threshold * 0.5:
        # And paths are similar length
        if abs(len(path1) - len(path2)) < max(len(path1), len(path2)) * 0.3:
            return True
    
    # Check overlap more carefully - need significant overlap
    overlap_count = 0
    sample_size = max(5, min(len(path1), len(path2)) // 5)
    for p1 in path1[::max(1, len(path1)//sample_size)]:
        for p2 in path2[::max(1, len(path2)//sample_size)]:
            dist = ((p1[0] - p2[0])**2 + (p1[1] - p2[1])**2)**0.5
            if dist < threshold * 0.7:
                overlap_count += 1
    
    # Require at least 30% overlap to consider duplicate
    min_overlap = max(3, min(len(path1), len(path2)) // sample_size * 0.3)
    return overlap_count >= min_overlap


@app.route('/api/create-mandala', methods=['POST'])
def create_mandala():
    """API endpoint to convert SVG to mandala pattern"""
    try:
        data = request.json
        svg_path = data.get('svg_path', '').strip()
        folder_name = data.get('folder_name', '').strip()
        segments = int(data.get('segments', 8))  # Number of segments (8 = octagon, 12 = dodecagon)
        
        if not svg_path and not folder_name:
            return jsonify({'error': 'Either svg_path or folder_name is required'}), 400
        
        mandala_paths = []
        
        if svg_path:
            # Convert single SVG
            if not os.path.exists(svg_path):
                # Try relative path
                if svg_path.startswith('/static/'):
                    svg_path = svg_path[8:]  # Remove '/static/'
                svg_path = os.path.join('static', svg_path.lstrip('/'))
                if not os.path.exists(svg_path):
                    return jsonify({'error': f'SVG file not found: {svg_path}'}), 404
            
            mandala_path = convert_svg_to_mandala(svg_path, segments=segments)
            rel_path = os.path.relpath(mandala_path)
            if not rel_path.startswith('static/'):
                rel_path = 'static/' + rel_path.lstrip('/')
            mandala_paths.append(f"/{rel_path.replace(os.sep, '/')}")
        else:
            # Convert all SVGs in folder
            folder_path = os.path.join(app.config['UPLOAD_FOLDER'], folder_name)
            if not os.path.exists(folder_path):
                return jsonify({'error': f'Folder {folder_name} not found'}), 404
            
            # Get all SVG files
            for filename in sorted(os.listdir(folder_path)):
                if filename.lower().endswith('.svg') and not filename.endswith('_mandala.svg'):
                    svg_file = os.path.join(folder_path, filename)
                    try:
                        mandala_path = convert_svg_to_mandala(svg_file, segments=segments)
                        rel_path = os.path.relpath(mandala_path)
                        if not rel_path.startswith('static/'):
                            rel_path = 'static/' + rel_path.lstrip('/')
                        mandala_paths.append(f"/{rel_path.replace(os.sep, '/')}")
                    except Exception as e:
                        print(f"Error converting {filename} to mandala: {str(e)}")
                        continue
        
        if not mandala_paths:
            return jsonify({'error': 'No SVGs were converted to mandalas'}), 404
        
        return jsonify({
            'success': True,
            'mandala_paths': mandala_paths,
            'count': len(mandala_paths),
            'segments': segments
        })
        
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        print(f"Error creating mandala: {error_trace}")
        return jsonify({
            'error': str(e),
            'traceback': error_trace if app.debug else None
        }), 500


def convert_svg_to_mandala(svg_path, segments=8):
    """
    Add SVG pattern fills to create mandala/Zentangle style
    Uses SVG <pattern> definitions for efficient pattern fills
    """
    import xml.etree.ElementTree as ET
    import random
    
    # Parse SVG
    tree = ET.parse(svg_path)
    root = tree.getroot()
    
    # Get SVG dimensions
    width = float(root.get('width', '1000'))
    height = float(root.get('height', '1000'))
    viewBox = root.get('viewBox', f'0 0 {width} {height}')
    
    # Find or create defs element
    ns_uri = 'http://www.w3.org/2000/svg'
    defs = root.find(f'{{{ns_uri}}}defs')
    if defs is None:
        defs = ET.Element(f'{{{ns_uri}}}defs')
        # Insert defs as first child
        if len(root) > 0:
            root.insert(0, defs)
        else:
            root.append(defs)
    
    # Remove old patterns if they exist
    for pid in ['pattern-dots', 'pattern-stripes', 'pattern-crosshatch', 'pattern-waves', 'pattern-spiral', 'pattern-hatch']:
        for old_pattern in defs.findall(f'{{{ns_uri}}}pattern'):
            if old_pattern.get('id') == pid:
                defs.remove(old_pattern)
                break
    
    # Create pattern definitions
    patterns = create_svg_patterns(defs)
    pattern_urls = [f"url(#{pid})" for pid in patterns.keys()]
    
    # Find all elements inside <defs> to exclude them
    defs_elements = set()
    defs = root.find(f'{{{ns_uri}}}defs')
    if defs is not None:
        for elem in defs.iter():
            defs_elements.add(elem)
    
    # Find all eligible elements (path, rect, circle, ellipse, polygon, polyline)
    eligible_tags = ['path', 'rect', 'circle', 'ellipse', 'polygon', 'polyline']
    changed = 0
    
    for tag in eligible_tags:
        for el in root.findall(f'.//{{http://www.w3.org/2000/svg}}{tag}'):
            # Skip elements inside <defs> (pattern definitions)
            if el in defs_elements:
                continue
            
            # For coloring book SVGs, paths typically have fill='none' and only stroke
            # We want to fill these closed shapes with patterns while keeping the stroke
            fill = (el.get('fill') or '').strip().lower()
            
            # Fill all shapes that have a stroke (they're likely closed shapes)
            # Skip only if it's explicitly a non-filled open path
            if fill == 'none' and tag == 'path':
                path_data = el.get('d', '')
                # If path is very short or doesn't look like a closed shape, skip it
                if not path_data or len(path_data) < 20:
                    continue
            
            # Assign random pattern fill
            el.set('fill', random.choice(pattern_urls))
            
            # Keep a crisp outline if not set
            if el.get('stroke') is None:
                el.set('stroke', '#000')
            if el.get('stroke-width') is None:
                el.set('stroke-width', '1')
            
            changed += 1
    
    # Save mandala SVG
    mandala_filename = os.path.basename(svg_path).rsplit('.', 1)[0] + '_mandala.svg'
    mandala_path = os.path.join(os.path.dirname(svg_path), mandala_filename)
    
    tree = ET.ElementTree(root)
    ET.indent(tree, space="  ")
    tree.write(mandala_path, encoding='utf-8', xml_declaration=True)
    
    print(f"Created mandala SVG: {mandala_path} (patterned {changed} element(s))")
    return mandala_path


def create_svg_patterns(defs_element):
    """
    Create SVG pattern definitions for mandala/Zentangle fills
    Returns dict mapping pattern IDs to pattern elements
    Lighter patterns for better visibility
    """
    import xml.etree.ElementTree as ET
    ns = 'http://www.w3.org/2000/svg'
    patterns = {}
    
    # Use lighter gray instead of black for patterns
    pattern_color = '#999999'  # Lighter gray
    
    # Pattern 1: Dots (sparser, lighter)
    pat_dots = ET.SubElement(defs_element, f'{{{ns}}}pattern', {
        'id': 'pattern-dots',
        'patternUnits': 'userSpaceOnUse',
        'width': '32',  # More spacing
        'height': '32'
    })
    bg1 = ET.SubElement(pat_dots, f'{{{ns}}}rect', {'width': '32', 'height': '32', 'fill': 'white'})
    dot = ET.SubElement(pat_dots, f'{{{ns}}}circle', {'r': '1.2', 'cx': '16', 'cy': '16', 'fill': pattern_color, 'opacity': '0.5'})
    patterns['pattern-dots'] = pat_dots
    
    # Pattern 2: Diagonal stripes (lighter, sparser)
    pat_stripes = ET.SubElement(defs_element, f'{{{ns}}}pattern', {
        'id': 'pattern-stripes',
        'patternUnits': 'userSpaceOnUse',
        'width': '28',  # More spacing
        'height': '28'
    })
    bg2 = ET.SubElement(pat_stripes, f'{{{ns}}}rect', {'width': '28', 'height': '28', 'fill': 'white'})
    line1 = ET.SubElement(pat_stripes, f'{{{ns}}}line', {
        'x1': '0', 'y1': '28', 'x2': '28', 'y2': '0',
        'stroke': pattern_color, 'stroke-width': '0.8', 'stroke-linecap': 'square', 'opacity': '0.4'
    })
    patterns['pattern-stripes'] = pat_stripes
    
    # Pattern 3: Crosshatch (lighter)
    pat_cross = ET.SubElement(defs_element, f'{{{ns}}}pattern', {
        'id': 'pattern-crosshatch',
        'patternUnits': 'userSpaceOnUse',
        'width': '24',  # More spacing
        'height': '24'
    })
    bg3 = ET.SubElement(pat_cross, f'{{{ns}}}rect', {'width': '24', 'height': '24', 'fill': 'white'})
    h = ET.SubElement(pat_cross, f'{{{ns}}}line', {
        'x1': '0', 'y1': '12', 'x2': '24', 'y2': '12',
        'stroke': pattern_color, 'stroke-width': '0.6', 'stroke-linecap': 'square', 'opacity': '0.3'
    })
    v = ET.SubElement(pat_cross, f'{{{ns}}}line', {
        'x1': '12', 'y1': '0', 'x2': '12', 'y2': '24',
        'stroke': pattern_color, 'stroke-width': '0.6', 'stroke-linecap': 'square', 'opacity': '0.3'
    })
    patterns['pattern-crosshatch'] = pat_cross
    
    # Pattern 4: Wavy lines (lighter)
    pat_waves = ET.SubElement(defs_element, f'{{{ns}}}pattern', {
        'id': 'pattern-waves',
        'patternUnits': 'userSpaceOnUse',
        'width': '40',  # More spacing
        'height': '40'
    })
    bg4 = ET.SubElement(pat_waves, f'{{{ns}}}rect', {'width': '40', 'height': '40', 'fill': 'white'})
    wave_path = ET.SubElement(pat_waves, f'{{{ns}}}path', {
        'd': 'M 0,20 Q 10,15 20,20 T 40,20',
        'stroke': pattern_color, 'stroke-width': '0.8', 'fill': 'none', 'opacity': '0.4'
    })
    patterns['pattern-waves'] = pat_waves
    
    # Pattern 5: Spiral (lighter)
    pat_spiral = ET.SubElement(defs_element, f'{{{ns}}}pattern', {
        'id': 'pattern-spiral',
        'patternUnits': 'userSpaceOnUse',
        'width': '40',  # More spacing
        'height': '40'
    })
    bg5 = ET.SubElement(pat_spiral, f'{{{ns}}}rect', {'width': '40', 'height': '40', 'fill': 'white'})
    spiral = ET.SubElement(pat_spiral, f'{{{ns}}}path', {
        'd': 'M 20,20 m -12,0 a 12,12 0 1,1 24,0 a 12,12 0 1,1 -24,0',
        'stroke': pattern_color, 'stroke-width': '0.8', 'fill': 'none', 'opacity': '0.4'
    })
    patterns['pattern-spiral'] = pat_spiral
    
    # Pattern 6: Light hatching
    pat_hatch = ET.SubElement(defs_element, f'{{{ns}}}pattern', {
        'id': 'pattern-hatch',
        'patternUnits': 'userSpaceOnUse',
        'width': '20',  # More spacing
        'height': '20'
    })
    bg6 = ET.SubElement(pat_hatch, f'{{{ns}}}rect', {'width': '20', 'height': '20', 'fill': 'white'})
    hatch_line = ET.SubElement(pat_hatch, f'{{{ns}}}line', {
        'x1': '0', 'y1': '0', 'x2': '20', 'y2': '20',
        'stroke': pattern_color, 'stroke-width': '0.6', 'opacity': '0.3'
    })
    patterns['pattern-hatch'] = pat_hatch
    
    return patterns


def get_path_bbox(path_data):
    """Extract bounding box from SVG path data"""
    import re
    
    # Extract all coordinates
    pattern = r'([+-]?\d*\.?\d+)'
    coords = re.findall(pattern, path_data)
    
    if len(coords) < 2:
        return None
    
    # Convert to floats
    try:
        nums = [float(c) for c in coords]
        xs = [nums[i] for i in range(0, len(nums), 2) if i + 1 < len(nums)]
        ys = [nums[i + 1] for i in range(0, len(nums), 2) if i + 1 < len(nums)]
        
        if not xs or not ys:
            return None
        
        return (min(xs), min(ys), max(xs), max(ys))
    except:
        return None


def generate_mandala_patterns(x, y, width, height, center_x, center_y):
    """
    Generate decorative mandala/Zentangle patterns within a bounding box
    """
    import math
    patterns = []
    
    # Calculate local center
    local_center_x = x + width / 2
    local_center_y = y + height / 2
    
    # Pattern 1: Concentric circles
    num_circles = min(5, int(min(width, height) / 15))
    for i in range(1, num_circles + 1):
        radius = min(width, height) * 0.1 * i
        if radius < min(width, height) / 2:
            # Create circle using arc commands
            patterns.append(f"M {local_center_x + radius} {local_center_y} A {radius} {radius} 0 1 1 {local_center_x - radius} {local_center_y} A {radius} {radius} 0 1 1 {local_center_x + radius} {local_center_y}")
    
    # Pattern 2: Radial lines (spokes)
    num_spokes = 8
    for i in range(num_spokes):
        angle = (360 / num_spokes) * i
        angle_rad = math.radians(angle)
        radius = min(width, height) * 0.4
        end_x = local_center_x + radius * math.cos(angle_rad)
        end_y = local_center_y + radius * math.sin(angle_rad)
        patterns.append(f"M {local_center_x} {local_center_y} L {end_x} {end_y}")
    
    # Pattern 3: Swirls/spirals
    num_spirals = 3
    for i in range(num_spirals):
        spiral_angle = (360 / num_spirals) * i
        spiral_angle_rad = math.radians(spiral_angle)
        spiral_path = []
        for t in range(0, 100, 5):
            t_rad = math.radians(t)
            radius = min(width, height) * 0.15 * (t / 100)
            px = local_center_x + radius * math.cos(t_rad + spiral_angle_rad)
            py = local_center_y + radius * math.sin(t_rad + spiral_angle_rad)
            if t == 0:
                spiral_path.append(f"M {px:.1f} {py:.1f}")
            else:
                spiral_path.append(f"L {px:.1f} {py:.1f}")
        patterns.append(" ".join(spiral_path))
    
    # Pattern 4: Flower petals
    num_petals = 6
    petal_radius = min(width, height) * 0.15
    for i in range(num_petals):
        angle = (360 / num_petals) * i
        angle_rad = math.radians(angle)
        petal_x = local_center_x + petal_radius * math.cos(angle_rad)
        petal_y = local_center_y + petal_radius * math.sin(angle_rad)
        # Create petal shape (simplified)
        patterns.append(f"M {local_center_x:.1f} {local_center_y:.1f} Q {petal_x:.1f} {petal_y:.1f} {petal_x + petal_radius * 0.3:.1f} {petal_y + petal_radius * 0.3:.1f}")
    
    # Pattern 5: Dots pattern
    dot_spacing = min(width, height) / 8
    for i in range(int(width / dot_spacing)):
        for j in range(int(height / dot_spacing)):
            dot_x = x + i * dot_spacing
            dot_y = y + j * dot_spacing
            if (dot_x - local_center_x)**2 + (dot_y - local_center_y)**2 < (min(width, height) / 2)**2:
                dot_size = 2
                patterns.append(f"M {dot_x - dot_size:.1f} {dot_y:.1f} L {dot_x + dot_size:.1f} {dot_y:.1f}")
                patterns.append(f"M {dot_x:.1f} {dot_y - dot_size:.1f} L {dot_x:.1f} {dot_y + dot_size:.1f}")
    
    # Pattern 6: Wavy lines
    num_waves = 3
    wave_amplitude = min(width, height) * 0.1
    wave_length = width / num_waves
    for i in range(num_waves):
        wave_y = y + height * (i + 1) / (num_waves + 1)
        wave_path = [f"M {x:.1f} {wave_y:.1f}"]
        for wx in range(int(x), int(x + width), 5):
            wy = wave_y + wave_amplitude * math.sin((wx - x) * 2 * math.pi / wave_length)
            wave_path.append(f"L {wx:.1f} {wy:.1f}")
        patterns.append(" ".join(wave_path))
    
    return patterns


def rotate_path(path_data, center_x, center_y, angle_degrees):
    """
    Rotate SVG path data around a center point
    
    Args:
        path_data: SVG path data string (e.g., "M 10 20 L 30 40")
        center_x: X coordinate of rotation center
        center_y: Y coordinate of rotation center
        angle_degrees: Rotation angle in degrees
    
    Returns:
        Rotated path data string
    """
    import math
    import re
    
    # Convert angle to radians
    angle_rad = math.radians(angle_degrees)
    cos_a = math.cos(angle_rad)
    sin_a = math.sin(angle_rad)
    
    def rotate_point(x, y):
        """Rotate a point around center"""
        # Translate to origin
        dx = x - center_x
        dy = y - center_y
        
        # Rotate
        new_x = dx * cos_a - dy * sin_a
        new_y = dx * sin_a + dy * cos_a
        
        # Translate back
        return new_x + center_x, new_y + center_y
    
    # Parse path commands and coordinates
    # Match commands (M, L, C, Q, Z, etc.) and numbers
    pattern = r'([MmLlHhVvCcSsQqTtAaZz])|([+-]?\d*\.?\d+)'
    tokens = re.findall(pattern, path_data)
    
    result = []
    i = 0
    
    while i < len(tokens):
        cmd = tokens[i][0]
        if cmd:
            result.append(cmd)
            i += 1
            
            # Get coordinates for this command
            coords = []
            while i < len(tokens) and not tokens[i][0]:
                try:
                    coords.append(float(tokens[i][1]))
                    i += 1
                except (ValueError, IndexError):
                    break
            
            # Rotate coordinates based on command type
            if cmd.upper() == 'M':  # Move to
                if len(coords) >= 2:
                    x, y = rotate_point(coords[0], coords[1])
                    result.append(f"{x:.2f}")
                    result.append(f"{y:.2f}")
            elif cmd.upper() == 'L':  # Line to
                if len(coords) >= 2:
                    x, y = rotate_point(coords[0], coords[1])
                    result.append(f"{x:.2f}")
                    result.append(f"{y:.2f}")
            elif cmd.upper() == 'Z':  # Close path
                pass  # No coordinates
            elif cmd.upper() == 'H':  # Horizontal line
                if len(coords) >= 1:
                    x, _ = rotate_point(coords[0], center_y)
                    result.append(f"{x:.2f}")
            elif cmd.upper() == 'V':  # Vertical line
                if len(coords) >= 1:
                    _, y = rotate_point(center_x, coords[0])
                    result.append(f"{y:.2f}")
            elif cmd.upper() in ['C', 'S']:  # Cubic bezier
                # Rotate all control points
                for j in range(0, len(coords), 2):
                    if j + 1 < len(coords):
                        x, y = rotate_point(coords[j], coords[j+1])
                        result.append(f"{x:.2f}")
                        result.append(f"{y:.2f}")
            elif cmd.upper() in ['Q', 'T']:  # Quadratic bezier
                # Rotate all control points
                for j in range(0, len(coords), 2):
                    if j + 1 < len(coords):
                        x, y = rotate_point(coords[j], coords[j+1])
                        result.append(f"{x:.2f}")
                        result.append(f"{y:.2f}")
            else:
                # For other commands, just add coordinates as-is
                for coord in coords:
                    result.append(f"{coord:.2f}")
        else:
            i += 1
    
    return ' '.join(result)


@app.route('/api/create-collage', methods=['POST'])
def create_collage():
    """API endpoint to create a thumbnail collage of generated images"""
    try:
        data = request.json
        folder_name = data.get('folder_name', '').strip()
        
        if not folder_name:
            return jsonify({'error': 'Folder name is required'}), 400
        
        # Path to the folder containing images
        folder_path = os.path.join(app.config['UPLOAD_FOLDER'], folder_name)
        
        if not os.path.exists(folder_path):
            return jsonify({'error': f'Folder {folder_name} not found'}), 404
        
        # Get all image files from the folder
        image_files = []
        for filename in sorted(os.listdir(folder_path)):
            if filename.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.bmp')):
                image_files.append(os.path.join(folder_path, filename))
        
        if not image_files:
            return jsonify({'error': 'No images found in the folder'}), 404
        
        # Create collage
        collage_path = create_thumbnail_collage(image_files, folder_path, folder_name)
        
        # Convert to URL
        rel_path = os.path.relpath(collage_path)
        if not rel_path.startswith('static/'):
            rel_path = 'static/' + rel_path.lstrip('/')
        collage_url = f"/{rel_path.replace(os.sep, '/')}"
        
        return jsonify({
            'success': True,
            'collage_url': collage_url,
            'image_count': len(image_files)
        })
        
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        print(f"Error creating collage: {error_trace}")
        return jsonify({
            'error': str(e),
            'traceback': error_trace if app.debug else None
        }), 500


def create_thumbnail_collage(image_paths, output_dir, folder_name, thumbnail_size=(200, 200), spacing=10):
    """
    Create a thumbnail collage from a list of images
    
    Args:
        image_paths: List of paths to image files
        output_dir: Directory to save the collage
        folder_name: Name of the folder (for naming the collage file)
        thumbnail_size: Size of each thumbnail (width, height)
        spacing: Spacing between thumbnails in pixels
    
    Returns:
        Path to the created collage image
    """
    if not image_paths:
        raise ValueError("No images provided for collage")
    
    # Calculate grid dimensions
    num_images = len(image_paths)
    cols = min(5, num_images)  # Max 5 columns
    rows = (num_images + cols - 1) // cols  # Ceiling division
    
    # Calculate collage dimensions
    thumb_width, thumb_height = thumbnail_size
    collage_width = cols * thumb_width + (cols + 1) * spacing
    collage_height = rows * thumb_height + (rows + 1) * spacing
    
    # Create blank collage image with white background
    collage = Image.new('RGB', (collage_width, collage_height), color='white')
    
    # Paste thumbnails into collage
    for idx, img_path in enumerate(image_paths):
        try:
            # Open and resize image
            img = Image.open(img_path)
            img.thumbnail(thumbnail_size, Image.Resampling.LANCZOS)
            
            # Create a white background for the thumbnail (in case image is smaller)
            thumb = Image.new('RGB', thumbnail_size, color='white')
            
            # Center the image on the thumbnail
            x_offset = (thumbnail_size[0] - img.size[0]) // 2
            y_offset = (thumbnail_size[1] - img.size[1]) // 2
            thumb.paste(img, (x_offset, y_offset))
            
            # Calculate position in grid
            row = idx // cols
            col = idx % cols
            
            x = col * thumb_width + (col + 1) * spacing
            y = row * thumb_height + (row + 1) * spacing
            
            # Paste thumbnail onto collage
            collage.paste(thumb, (x, y))
            
        except Exception as e:
            print(f"Error processing image {img_path}: {str(e)}")
            continue
    
    # Save collage
    collage_filename = f"{folder_name}_collage.png"
    collage_path = os.path.join(output_dir, collage_filename)
    collage.save(collage_path, 'PNG', quality=95)
    
    print(f"Created collage: {collage_path} ({num_images} images)")
    return collage_path


@app.route('/static/<path:filename>')
def serve_static(filename):
    """Serve static files"""
    return send_from_directory('static', filename)


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5001))
    print("=" * 50)
    print("🆓 FREE Image Generation Server")
    print("Supports: Stability AI & Grok/xAI")
    print(f"Open your browser: http://localhost:{port}")
    print("=" * 50)
    app.run(debug=True, host='0.0.0.0', port=port)

