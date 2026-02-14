"""Generate a sample test video for demonstration purposes."""

import cv2
import numpy as np
from pathlib import Path


def create_sample_video(output_path: str = "sample_inputs/run_video.mp4"):
    """Create a simple test video simulating a login flow."""
    
    # Video settings
    width, height = 1280, 720
    fps = 30
    duration_per_scene = 3  # seconds per scene
    
    # Define scenes (simulating a login flow)
    scenes = [
        {"bg_color": (255, 255, 255), "text": "Login Page", "elements": ["Username", "Password", "Log In"]},
        {"bg_color": (255, 255, 255), "text": "Username Field Selected", "elements": ["Username*", "Password", "Log In"]},
        {"bg_color": (255, 255, 255), "text": "Entering Username", "elements": ["testuser@example.com", "Password", "Log In"]},
        {"bg_color": (255, 255, 255), "text": "Password Field Selected", "elements": ["testuser@example.com", "Password*", "Log In"]},
        {"bg_color": (255, 255, 255), "text": "Entering Password", "elements": ["testuser@example.com", "********", "Log In"]},
        {"bg_color": (240, 240, 255), "text": "Clicking Login", "elements": ["testuser@example.com", "********", "[Log In]"]},
        {"bg_color": (220, 255, 220), "text": "Dashboard", "elements": ["Welcome, Test User", "Home", "Settings"]},
    ]
    
    # Create video writer
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))
    
    for scene_idx, scene in enumerate(scenes):
        frames_per_scene = fps * duration_per_scene
        
        for frame_idx in range(frames_per_scene):
            # Create frame with background color
            frame = np.full((height, width, 3), scene["bg_color"], dtype=np.uint8)
            
            # Draw title
            cv2.putText(frame, scene["text"], (50, 80), 
                       cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 0, 0), 2)
            
            # Draw UI elements
            y_offset = 200
            for i, element in enumerate(scene["elements"]):
                # Draw box
                box_x, box_y = 400, y_offset + i * 100
                box_w, box_h = 480, 60
                
                # Highlight selected element
                if "*" in element or "[" in element:
                    cv2.rectangle(frame, (box_x-2, box_y-2), 
                                 (box_x + box_w + 2, box_y + box_h + 2), 
                                 (0, 120, 255), 3)
                    element = element.replace("*", "").replace("[", "").replace("]", "")
                
                cv2.rectangle(frame, (box_x, box_y), 
                             (box_x + box_w, box_y + box_h), 
                             (200, 200, 200), 2)
                
                # Draw text
                cv2.putText(frame, element, (box_x + 20, box_y + 40),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.9, (50, 50, 50), 2)
            
            # Add timestamp
            timestamp = (scene_idx * duration_per_scene) + (frame_idx / fps)
            cv2.putText(frame, f"Time: {timestamp:.1f}s", (width - 200, height - 30),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (100, 100, 100), 1)
            
            out.write(frame)
    
    out.release()
    print(f"Sample video created: {output_path}")
    print(f"Duration: {len(scenes) * duration_per_scene} seconds")
    print(f"Resolution: {width}x{height}")


if __name__ == "__main__":
    Path("sample_inputs").mkdir(exist_ok=True)
    create_sample_video()
