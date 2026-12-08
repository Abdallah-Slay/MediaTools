"""
Create an icon for MediaTools application
This script generates a professional icon representing media tools functionality
"""
from PIL import Image, ImageDraw

def rounded_rectangle(draw, xy, radius, fill=None, outline=None, width=1):
    """Draw a rounded rectangle"""
    x1, y1, x2, y2 = xy
    # Draw main rectangle
    draw.rectangle([x1 + radius, y1, x2 - radius, y2], fill=fill, outline=None)
    draw.rectangle([x1, y1 + radius, x2, y2 - radius], fill=fill, outline=None)
    # Draw corners
    draw.ellipse([x1, y1, x1 + 2*radius, y1 + 2*radius], fill=fill, outline=None)
    draw.ellipse([x2 - 2*radius, y1, x2, y1 + 2*radius], fill=fill, outline=None)
    draw.ellipse([x1, y2 - 2*radius, x1 + 2*radius, y2], fill=fill, outline=None)
    draw.ellipse([x2 - 2*radius, y2 - 2*radius, x2, y2], fill=fill, outline=None)
    # Draw outline if specified
    if outline:
        # Simplified outline - draw main lines
        draw.rectangle([x1 + radius, y1, x2 - radius, y2], fill=None, outline=outline, width=width)
        draw.rectangle([x1, y1 + radius, x2, y2 - radius], fill=None, outline=outline, width=width)

def create_icon():
    # Create a 256x256 image (standard icon size)
    size = 256
    img = Image.new('RGBA', (size, size), (0, 0, 0, 0))  # Transparent background
    draw = ImageDraw.Draw(img)

    # Define colors (modern, vibrant palette)
    primary_color = (52, 152, 219)      # Blue - main background
    secondary_color = (46, 204, 113)    # Green - play button
    accent_color = (241, 196, 15)       # Yellow/Gold - highlights
    dark_bg = (44, 62, 80)              # Dark blue-gray
    white = (255, 255, 255)             # White for contrast

    # Draw rounded square background (modern look)
    margin = 25
    corner_radius = 30

    # Create rounded rectangle background
    # Main background
    rounded_rectangle(draw, [margin, margin, size-margin, size-margin],
                      radius=corner_radius, fill=primary_color)

    # Inner shadow effect
    inner_margin = 35
    rounded_rectangle(draw, [inner_margin, inner_margin, size-inner_margin, size-inner_margin],
                      radius=corner_radius-5, fill=dark_bg)

    # Draw main play button (triangle) - representing media/video
    play_size = 90
    play_x = size // 2 - play_size // 2
    play_y = size // 2 - play_size // 2

    # Play triangle points (centered)
    triangle_points = [
        (play_x, play_y + play_size // 6),
        (play_x, play_y + play_size - play_size // 6),
        (play_x + play_size, play_y + play_size // 2)
    ]
    draw.polygon(triangle_points, fill=secondary_color)

    # Add highlight to play button
    highlight_points = [
        (play_x + 5, play_y + play_size // 4),
        (play_x + 5, play_y + play_size - play_size // 4),
        (play_x + play_size - 10, play_y + play_size // 2)
    ]
    draw.polygon(highlight_points, fill=(60, 220, 130))  # Lighter green

    # Draw download arrow (top right) - representing YouTube downloads
    arrow_size = 40
    arrow_x = size - 70
    arrow_y = 45

    # Arrow shaft (vertical line)
    draw.rectangle([arrow_x + arrow_size//3, arrow_y + arrow_size//3,
                   arrow_x + arrow_size//3 + arrow_size//4, arrow_y + arrow_size],
                  fill=accent_color)

    # Arrow head (pointing down - download symbol)
    arrow_head = [
        (arrow_x + arrow_size//6, arrow_y + arrow_size),
        (arrow_x + arrow_size//2, arrow_y + arrow_size + arrow_size//2),
        (arrow_x + arrow_size - arrow_size//6, arrow_y + arrow_size)
    ]
    draw.polygon(arrow_head, fill=accent_color)

    # Draw conversion symbol (bottom left) - representing format conversion
    convert_size = 35
    convert_x = 50
    convert_y = size - 75

    # Draw circular arrows (conversion symbol) - two overlapping arcs
    # Top arc (clockwise)
    draw.arc([convert_x, convert_y, convert_x + convert_size, convert_y + convert_size],
             45, 225, fill=accent_color, width=5)

    # Bottom arc (counter-clockwise)
    draw.arc([convert_x + convert_size//3, convert_y + convert_size//3,
              convert_x + convert_size - convert_size//3, convert_y + convert_size - convert_size//3],
             225, 45, fill=accent_color, width=5)

    # Draw file/edit symbol (bottom right) - representing file operations
    file_size = 28
    file_x = size - 75
    file_y = size - 75

    # File/document rectangle
    rounded_rectangle(draw, [file_x, file_y, file_x + file_size, file_y + int(file_size * 1.3)],
                      radius=3, fill=secondary_color, outline=white, width=2)

    # File fold corner (top left)
    fold_size = file_size // 3
    fold_points = [
        (file_x, file_y),
        (file_x + fold_size, file_y),
        (file_x + fold_size, file_y + fold_size),
        (file_x, file_y + fold_size)
    ]
    draw.polygon(fold_points, fill=dark_bg)

    # Add lines to represent text/document
    line_y = file_y + fold_size + 5
    for i in range(3):
        draw.line([file_x + 5, line_y + i*6, file_x + file_size - 5, line_y + i*6],
                 fill=white, width=2)

    # Save as ICO file with multiple sizes
    sizes = [(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    icons = []

    for s in sizes:
        resized = img.resize(s, Image.Resampling.LANCZOS)
        icons.append(resized)

    # Save ICO file
    output_path = 'icon.ico'
    icons[0].save(output_path, format='ICO', sizes=[(s.width, s.height) for s in icons])

    print(f"Icon created successfully: {output_path}")
    print(f"Size: {size}x{size} pixels")
    print("\nIcon features:")
    print("  - Play button: Media playback")
    print("  - Download arrow: YouTube downloads")
    print("  - Circular arrows: File conversion")
    print("  - File symbol: File operations")

    return output_path

if __name__ == "__main__":
    try:
        create_icon()
        print("\n✅ Icon ready! You can now rebuild your executable with:")
        print("   python build_exe.py")
        print("\n   Or update MediaTools.spec to include: icon='icon.ico'")
    except ImportError:
        print("Error: PIL/Pillow is required to create the icon.")
        print("Install it with: pip install Pillow")
    except Exception as e:
        print(f"Error creating icon: {e}")

